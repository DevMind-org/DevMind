# Release checks

CI runs unprivileged on GitHub-hosted workers. The targeted review workflow runs only on pushes to main or submission/verified with relevant changes, or manual dispatch on those branches. No pull request code runs in that job. Checkout credentials are discarded. There are no deployment credentials, PR comments, network model calls or self-hosted runners. The job downloads pinned public model weights for CPU inference. Output is an untrusted JSON artifact.

The script checks at most eight bounded changed Python files in the last commit. With no Python change it reviews the postage fixture. It inventories docstrings, reports AST complexity and standards findings, requests a model review and runs the corrected reference fixture in Docker. The repository suite runs separately. The advisory review does not certify the entire repository or deploy it.

Run `python -m scripts.review_ci` in an environment with the dependencies from the workflow. Exit 0 means a response and passing fixture without syntax findings. Use `--scenario regression` for the uncorrected fixture (1) or `--scenario offline` for deliberately missing inference (2). Missing dependencies or blocked inputs fail closed. Inspect review.json before promotion. Rebuild the approved commit, restrict network and privileges, smoke-test the staging endpoint and restore the previous image on failure.
