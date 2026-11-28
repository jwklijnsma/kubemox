# Repository layout

```text
kubemox/                  Python package
  config.py               config.yaml loading and validation
  pve.py                  Proxmox API: managed VMs, VMIDs, node placement
  ipam.py                 IP pool allocation
  inventory.py            Ansible dynamic inventory (kube_node)
  runner.py               scale up/down: provision -> kubespray -> deprovision
  controller.py           autoscaler loop and decision rules
  cli.py                  kubemox command
ansible/
  playbooks/provision.yml     clone template, cloud-init, grow disk, start, wait
  playbooks/deprovision.yml   stop + delete (only VMs tagged kubemox)
  inventory/kubemox_inventory.py
deploy/                   kustomize: namespace, RBAC, Deployment, example config + inventory
docs/                     this site (Zensical)
scripts/create-template.sh
tests/                    unit tests with fake Proxmox and Kubernetes APIs
Dockerfile                image with kubespray + kubemox
```
