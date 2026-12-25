Source of each released version: pyide-X.Y.Z.py
When you push a tag vX.Y.Z, the build uses releases/pyide-X.Y.Z.py if it exists,
otherwise it uses pyide.py. So one commit can hold several versions and you can
push their tags one after another (or all together).
