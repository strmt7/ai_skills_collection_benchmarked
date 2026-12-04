"""Canonical checkout paths for bootstrap, catalog and provider operations."""

from __future__ import annotations

import os
import stat
from pathlib import Path, PurePosixPath


def checked_path(root: Path, relative: str) -> Path:
    """Resolve a portable publication path inside the stated workspace.

    Parameters
    ----------
    root : Path
        Directory that contains the publication inputs or outputs.
    relative : str
        Canonical relative POSIX path.

    Returns
    -------
    Path
        Path rooted at the supplied directory.

    Raises
    ------
    ValueError
        If the path is noncanonical, linked, or outside the directory.
    """
    name = PurePosixPath(relative)
    parts = name.parts
    if not parts or name.as_posix() != relative or "\\" in relative or ":" in relative:
        raise ValueError(f"noncanonical publication path: {relative}")
    if name.is_absolute() or any(part in {".", ".."} for part in parts):
        raise ValueError(f"external publication path: {relative}")
    path = root.joinpath(*parts)
    for item in (path, *path.parents):
        if item == root:
            break
        if item.is_symlink() or (
            item.exists() and getattr(item.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError(f"linked publication path: {relative}")
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"publication path escapes root: {relative}")
    return path


def publish_fresh_directory(staged: Path, destination: Path) -> None:
    """Install an owned, verified directory at a new path.

    Parameters
    ----------
    staged : Path
        Complete private directory on the destination's filesystem.
    destination : Path
        New path beneath an existing parent directory.

    Raises
    ------
    OSError
        If the destination already exists or the directory cannot be moved.
    """
    # Windows rename rejects an existing path. On POSIX, reserve the name
    # exclusively and replace only that empty reservation.
    if os.name == "nt":
        staged.rename(destination)
        return
    destination.mkdir(mode=0o700)
    try:
        staged.replace(destination)
    except BaseException as error:
        try:
            destination.rmdir()
        except OSError as cleanup_error:
            error.add_note(f"Cleanup of the installation reservation at {destination} failed ({cleanup_error})")
        raise
