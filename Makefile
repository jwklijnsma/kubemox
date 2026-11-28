# Playbook mode: run from your laptop / jumphost with a local kubespray checkout.
#   export PVE_TOKEN_ID='root@pam!kubemox' PVE_TOKEN_SECRET=...
#   export KUBEMOX_CONFIG=./config.yaml
KUBEMOX ?= kubemox
N ?= 1

.PHONY: install up down list inventory test lint image
install:
	pip install -e '.[dev]'
	ansible-galaxy collection install -r ansible/requirements.yml

up:            ## add N workers: make up N=2
	$(KUBEMOX) up $(N)

down:          ## remove one: make down NODE=k8s-auto-7001
	$(KUBEMOX) down $(NODE)

list:
	$(KUBEMOX) list

inventory:
	$(KUBEMOX) inventory

test:
	pytest -q

lint:
	ruff check kubemox tests
	cd ansible && ansible-lint playbooks/

image:
	docker build -t ghcr.io/jwklijnsma/kubemox:dev .
