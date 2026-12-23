import os

# GitPython raises at import when there is no `git` program, which kept the whole app from
# starting on a PC without Git. With this it fails only where Git is really used.
os.environ.setdefault("GIT_PYTHON_REFRESH", "quiet")
