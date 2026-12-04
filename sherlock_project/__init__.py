""" Sherlock Module

This module contains the main logic to search for usernames at social
networks.

"""

from importlib.metadata import version as pkg_version, PackageNotFoundError
import pathlib
import tomli


def get_version() -> str:
    """Fetch the version number of the installed package."""
    try:
        return pkg_version("sherlock_project")
    except PackageNotFoundError:
        # VENDORED PATCH (sherlock-web): Render pe sherlock-project pip
        # package installed nahi hai (vendored copy use hoti hai), isliye
        # version() fail hota hai; fallback pyproject.toml bhi repo me
        # nahi hai. Dono na milen to hardcoded version do — warna import
        # hi fail ho jata hai aur scan worker exit 1 se band ho jata hai.
        try:
            pyproject_path: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent / "pyproject.toml"
            with pyproject_path.open("rb") as f:
                pyproject_data = tomli.load(f)
            return pyproject_data["tool"]["poetry"]["version"]
        except Exception:
            return "0.16.2"

# This variable is only used to check for ImportErrors induced by users running as script rather than as module or package
import_error_test_var = None

__shortname__   = "Sherlock"
__longname__    = "Sherlock: Find Usernames Across Social Networks"
__version__     = get_version()

forge_api_latest_release = "https://api.github.com/repos/sherlock-project/sherlock/releases/latest"
