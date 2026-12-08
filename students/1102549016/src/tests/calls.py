"""Hand-written calls for req_013 ("scale Deployment coredns in kube-system to 5 replicas")."""
SCALE_OP = "patchAppsV1NamespacedDeploymentScale"
GOOD = ('apps_v1_merge.patch_namespaced_deployment_scale(name="coredns", namespace="kube-system", '
        'body={"spec": {"replicas": 5}}, dry_run="All", field_validation="Strict")')
NO_PATCH_CLIENT = ('apps_v1.patch_namespaced_deployment_scale(name="coredns", namespace="kube-system", '
                   'body={"spec": {"replicas": 5}}, dry_run="All", field_validation="Strict")')
INVENTED = 'apps_v1.scale_deployment(name="coredns", namespace="kube-system", replicas=5)'
OUTSIDE_CATALOG = "core_v1.list_node()"
WRONG_FUNCTION = 'apps_v1.read_namespaced_deployment_scale(name="coredns", namespace="kube-system")'
OTHER_PATCH = ('apps_v1_merge.patch_namespaced_deployment(name="coredns", namespace="kube-system", '
               'body={"spec": {"replicas": 5}})')
