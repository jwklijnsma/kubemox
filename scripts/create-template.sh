#!/usr/bin/env bash
# Run on a Proxmox VE node: builds an Ubuntu 24.04 cloud-init template for kubemox.
#   ./create-template.sh [VMID] [STORAGE] [BRIDGE]
set -euo pipefail
VMID=${1:-9000}
STORAGE=${2:-local-lvm}
BRIDGE=${3:-vmbr0}
IMG=noble-server-cloudimg-amd64.img
URL=https://cloud-images.ubuntu.com/noble/current/$IMG

cd /var/lib/vz/template/iso 2>/dev/null || cd /tmp
[ -f "$IMG" ] || wget -q --show-progress "$URL"

# bake qemu-guest-agent into the image when virt-customize is available
if command -v virt-customize >/dev/null; then
  virt-customize -a "$IMG" --install qemu-guest-agent --run-command 'truncate -s 0 /etc/machine-id'
else
  echo "tip: apt install libguestfs-tools to bake qemu-guest-agent into the image"
fi

qm create "$VMID" --name k8s-worker-template --ostype l26 --machine q35 \
  --cores 2 --memory 4096 --cpu host --agent enabled=1 \
  --net0 "virtio,bridge=$BRIDGE" --scsihw virtio-scsi-single \
  --serial0 socket --vga serial0
qm importdisk "$VMID" "$IMG" "$STORAGE"
qm set "$VMID" --scsi0 "$STORAGE:vm-$VMID-disk-0,discard=on,ssd=1" --boot order=scsi0 \
  --ide2 "$STORAGE:cloudinit"
qm template "$VMID"
echo "template $VMID ready on $(hostname)"
