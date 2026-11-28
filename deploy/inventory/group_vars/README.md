Copy the `group_vars/` of the kubespray inventory your cluster was deployed with into
this folder (`all/`, `k8s_cluster/`, ...). Scale-up must use the same settings
(kube_version, CNI, container runtime, ...) or the new node will not match the cluster.
