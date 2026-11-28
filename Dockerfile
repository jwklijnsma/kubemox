# Runner/controller image: kubespray + this project.
# KUBESPRAY_VERSION must match the kubespray release your cluster was deployed with.
ARG PYTHON_VERSION=3.12
FROM python:${PYTHON_VERSION}-slim

ARG KUBESPRAY_VERSION=v2.29.1
ENV KUBESPRAY_DIR=/opt/kubespray \
    KUBEMOX_CONFIG=/etc/kubemox/config.yaml \
    KUBEMOX_PLAYBOOK_DIR=/app/ansible \
    PYTHONUNBUFFERED=1 \
    ANSIBLE_HOST_KEY_CHECKING=False

RUN apt-get update \
 && apt-get install -y --no-install-recommends git openssh-client rsync ca-certificates tini \
 && rm -rf /var/lib/apt/lists/*

RUN git clone --depth 1 --branch "${KUBESPRAY_VERSION}" https://github.com/kubernetes-sigs/kubespray.git ${KUBESPRAY_DIR} \
 && pip install --no-cache-dir -r ${KUBESPRAY_DIR}/requirements.txt

WORKDIR /app
COPY pyproject.toml README.md ./
COPY kubemox ./kubemox
COPY ansible ./ansible
RUN pip install --no-cache-dir . \
 && ansible-galaxy collection install -r ansible/requirements.yml -p /usr/share/ansible/collections \
 && chmod +x ansible/inventory/kubemox_inventory.py

# kubespray keeps its fact cache in /tmp; run as non-root
RUN useradd -u 10001 -m kubemox && mkdir -p /etc/kubemox && chown -R kubemox /app
USER 10001

ENTRYPOINT ["/usr/bin/tini", "--", "kubemox"]
CMD ["controller"]
