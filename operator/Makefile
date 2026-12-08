# GeoQB operator — build, test and deploy.
IMG ?= geoqb-operator:latest

# Pinned tool versions (installed into ./bin on demand).
CONTROLLER_TOOLS_VERSION ?= v0.16.5
ENVTEST_VERSION ?= release-0.19
ENVTEST_K8S_VERSION ?= 1.31.0

LOCALBIN ?= $(shell pwd)/bin
CONTROLLER_GEN ?= $(LOCALBIN)/controller-gen
ENVTEST ?= $(LOCALBIN)/setup-envtest

.PHONY: all
all: build

$(LOCALBIN):
	mkdir -p $(LOCALBIN)

.PHONY: controller-gen
controller-gen: $(LOCALBIN) ## Install controller-gen into ./bin.
	@test -x $(CONTROLLER_GEN) || \
		GOBIN=$(LOCALBIN) go install sigs.k8s.io/controller-tools/cmd/controller-gen@$(CONTROLLER_TOOLS_VERSION)

.PHONY: manifests
manifests: controller-gen ## Regenerate the CRD and RBAC from the Go markers.
	$(CONTROLLER_GEN) rbac:roleName=geoqb-operator-manager-role crd \
		paths="./..." output:crd:artifacts:config=config/crd/bases

.PHONY: generate
generate: controller-gen ## Regenerate zz_generated.deepcopy.go from the API types.
	$(CONTROLLER_GEN) object paths="./api/..."

.PHONY: fmt
fmt: ## Run go fmt.
	go fmt ./...

.PHONY: vet
vet: ## Run go vet.
	go vet ./...

.PHONY: envtest
envtest: $(LOCALBIN) ## Install setup-envtest into ./bin.
	@test -x $(ENVTEST) || \
		GOBIN=$(LOCALBIN) go install sigs.k8s.io/controller-runtime/tools/setup-envtest@$(ENVTEST_VERSION)

.PHONY: test
test: fmt vet envtest ## Run unit, fake-client and envtest integration tests.
	KUBEBUILDER_ASSETS="$(shell $(ENVTEST) use $(ENVTEST_K8S_VERSION) --bin-dir $(LOCALBIN) -p path)" \
		go test ./... -coverprofile cover.out

.PHONY: build
build: fmt vet ## Build the manager binary into ./bin.
	go build -o bin/manager cmd/main.go

.PHONY: run
run: ## Run the operator against the cluster in ~/.kube/config.
	go run ./cmd/main.go

.PHONY: docker-build
docker-build: ## Build the operator image (IMG=...).
	docker build -t ${IMG} .

.PHONY: docker-push
docker-push: ## Push the operator image.
	docker push ${IMG}

.PHONY: install
install: ## Install just the CRD.
	kubectl apply -k config/crd

.PHONY: uninstall
uninstall: ## Remove the CRD.
	kubectl delete -k config/crd

.PHONY: deploy
deploy: ## Install the CRD, RBAC and controller manager.
	kubectl apply -k config/default

.PHONY: undeploy
undeploy: ## Remove the operator.
	kubectl delete -k config/default
