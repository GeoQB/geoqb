"""
Example stacks: ready-made stacks that any account can set up on request.

Setting up an example goes through the same code as creating a workspace,
its layers and its profiles by hand, so building, quotas and checks are the
same. The definitions are in app/examples.py.
"""

import logging
import uuid
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app import examples
from app.api.v1 import layers as layers_api
from app.api.v1 import query as query_api
from app.api.v1 import workspaces as workspaces_api
from app.auth import get_current_active_user
from app.database import get_db
from app.models import Layer, LayerStatus, Profile, UsageEvent, User, Workspace
from app.schemas import (
    ExampleResponse,
    ExampleSetupResponse,
    LayerCreate,
    ProfileWrite,
    WorkspaceCreate,
    WorkspaceResponse,
)
from app.services.ingestion import build_stopped
from app.services.quota import layer_usage

router = APIRouter(prefix="/examples", tags=["examples"])
logger = logging.getLogger(__name__)

# Recorded when an example is set up; resource_id is the workspace. This is how
# an account's copy is found again without a column on the workspace.
EVENT = "example_created"


def _copy_of(db: Session, user: User, example_id: str) -> Optional[Workspace]:
    """
    The user's copy of this example, if it still exists. Should two set-ups
    at the same moment have made two copies, the older one is the copy.
    """
    rows = (
        db.query(UsageEvent, Workspace)
        .join(Workspace, Workspace.id == UsageEvent.resource_id)
        .filter(
            UsageEvent.user_id == user.id,
            UsageEvent.event_type == EVENT,
            Workspace.user_id == user.id,
        )
        .order_by(UsageEvent.created_at, UsageEvent.id)
        .all()
    )
    for event, workspace in rows:
        if (event.extra_metadata or {}).get("example") == example_id:
            return workspace
    return None


def _describe(example: dict, workspace_id: Optional[str]) -> dict:
    """An example as the API shows it."""
    layers = []
    for item in example["layers"]:
        entry = examples.catalog_entry(item["catalog_id"])
        layers.append(
            {
                "catalog_id": entry["id"],
                "name": entry["label"],
                "role": item["role"],
                "tags": entry["tags"],
                "polarity": entry["polarity"],
                "reach_m": entry["reach_m"],
                "max_count": entry["max_count"],
            }
        )
    return {
        "id": example["id"],
        "name": example["name"],
        "summary": example["summary"],
        "description": example["description"],
        **example["area"],
        "layers": layers,
        "profiles": example["profiles"],
        "questions": example["questions"],
        "workspace_id": workspace_id,
    }


def _remove(db: Session, workspace_id: str) -> None:
    """Delete a workspace that was made for an example but is not kept."""
    db.rollback()
    try:
        workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if workspace is not None:
            db.delete(workspace)
            db.commit()
    except Exception:
        # The caller raises its own error; this one is only logged.
        db.rollback()
        logger.exception("Could not remove the half-built example %s", workspace_id)


def _setup(db: Session, example: dict, workspace: Workspace, created: bool) -> dict:
    """The answer to a set-up: the example and the account's stack as it is now."""
    layers = db.query(Layer).filter(Layer.workspace_id == workspace.id).all()
    profiles = db.query(Profile).filter(Profile.workspace_id == workspace.id).all()
    summary = WorkspaceResponse.model_validate(workspace)
    summary.layer_count = len(layers)
    return {
        "created": created,
        "example": _describe(example, workspace.id),
        "workspace": summary,
        "layers": layers,
        "profiles": profiles,
    }


@router.get("", response_model=List[ExampleResponse])
async def list_examples(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Ready-made example stacks that you can set up in your account.

    Each example says what it shows, which layers and profiles it creates and
    which questions it answers, each with the query and its arguments.
    **workspace_id** is your copy of the example, or null if you have none.
    """
    result = []
    for example in examples.EXAMPLES:
        copy = _copy_of(db, current_user, example["id"])
        result.append(_describe(example, copy.id if copy else None))
    return result


@router.post(
    "/{example_id}",
    response_model=ExampleSetupResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        200: {
            "model": ExampleSetupResponse,
            "description": "You already have the example; nothing new was created",
        }
    },
)
async def set_up_example(
    example_id: str,
    background_tasks: BackgroundTasks,
    response: Response,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Set up an example in your account: a stack with its layers and profiles.

    The layers are built from OpenStreetMap in the background, as for any new
    layer, and count against the layer quota; the example needs room for all
    of them. If you already have the example, nothing is created and the
    answer (200 instead of 201) is your copy; layers of it whose build failed,
    or stopped because the API was stopped, are built again. Deleted layers and
    a changed or deleted profile are not restored: to start over, delete the
    stack and set up the example again.
    """
    example = examples.get(example_id)
    if example is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                f"Example '{example_id}' not found. "
                f"Examples: {', '.join(examples.ids())}"
            ),
        )

    copy = _copy_of(db, current_user, example_id)
    if copy is not None:
        # Nothing new is created, but layers whose build failed (usually a busy
        # Overpass server) or stopped (the API was stopped during the build) are
        # built again. Deleted layers and a changed profile stay as they are.
        layers = (
            db.query(Layer)
            .filter(Layer.workspace_id == copy.id, Layer.layer_type != "upload")
            .all()
        )
        for layer in layers:
            if layer.status == LayerStatus.FAILED or build_stopped(layer):
                await layers_api.reingest_layer(
                    copy.id, layer.id, background_tasks, current_user, db
                )
        response.status_code = status.HTTP_200_OK
        return _setup(db, example, copy, created=False)

    # All layers or none: a half-built example would explain nothing.
    needed = len(example["layers"])
    layer_count, limit = layer_usage(db, current_user)
    if limit is not None and needed > limit:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"The example needs {needed} layers, but your plan allows only "
                f"{limit}, so it cannot be set up on this plan."
            ),
        )
    if limit is not None and layer_count + needed > limit:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"The example needs {needed} layers, but your plan allows {limit} "
                f"and {layer_count} are in use. Delete layers or stacks you no "
                "longer need, then try again."
            ),
        )

    created = await workspaces_api.create_workspace(
        WorkspaceCreate(
            name=example["name"], description=example["summary"], **example["area"]
        ),
        current_user,
        db,
    )
    try:
        layer_ids = {}
        for item in example["layers"]:
            entry = examples.catalog_entry(item["catalog_id"])
            layer = await layers_api.create_layer(
                created.id,
                LayerCreate(
                    name=entry["label"],
                    layer_type="catalog",
                    tags=entry["tags"],
                    polarity=entry["polarity"],
                    reach_m=entry["reach_m"],
                    max_count=entry["max_count"],
                    value_tag=entry.get("value_tag"),
                ),
                background_tasks,
                current_user,
                db,
            )
            layer_ids[entry["id"]] = layer.id
        for profile in example["profiles"]:
            await query_api.write_profile(
                created.id,
                profile["name"],
                ProfileWrite(
                    description=profile["description"],
                    weights={
                        layer_ids[catalog_id]: weight
                        for catalog_id, weight in profile["weights"].items()
                    },
                ),
                current_user,
                db,
            )
        db.add(
            UsageEvent(
                id=str(uuid.uuid4()),
                user_id=current_user.id,
                event_type=EVENT,
                resource_id=created.id,
                quantity=1,
                extra_metadata={"example": example_id},
            )
        )
        db.commit()
    except Exception:
        # Any error, for example the quota used up by another request in the
        # meantime or a database error, leaves no half-built example behind.
        # The builds queued so far never run: an error answer drops them.
        _remove(db, created.id)
        raise

    # Two set-ups at the same moment, for example on two API processes, both
    # find no copy and both make one. The older copy stays; this one is removed
    # again, and its queued builds find no layer and stop.
    copy = _copy_of(db, current_user, example_id)
    if copy is not None and copy.id != created.id:
        _remove(db, created.id)
        response.status_code = status.HTTP_200_OK
        return _setup(db, example, copy, created=False)

    workspace = db.query(Workspace).filter(Workspace.id == created.id).first()
    return _setup(db, example, workspace, created=True)
