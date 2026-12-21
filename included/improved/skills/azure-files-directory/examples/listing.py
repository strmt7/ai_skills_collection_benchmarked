"""Stream Azure Files names without hiding incomplete listings."""

from collections.abc import Generator, Iterator

from azure.storage.fileshare import ShareDirectoryClient


def file_names(directory: ShareDirectoryClient) -> Iterator[str]:
    """Consume the complete listing while the caller owns the client."""
    for entry in directory.list_directories_and_files():
        if not entry.is_directory:
            yield entry.name


def walk_files(directory: ShareDirectoryClient, *, max_depth: int) -> Generator[str, None, None]:
    """Yield paths relative to the starting directory or fail if the walk exceeds its depth budget."""
    if type(max_depth) is not int or max_depth < 0:
        raise ValueError("Expected a nonnegative integer depth")

    def visit(parent: ShareDirectoryClient, prefix: str, depth: int) -> Iterator[str]:
        for entry in parent.list_directories_and_files(results_per_page=256):
            path = prefix + entry.name
            if not entry.is_directory:
                yield path
            elif depth == max_depth:
                raise OverflowError("Directory depth limit reached before completing the listing")
            else:
                with parent.get_subdirectory_client(entry.name) as child:
                    yield from visit(child, path + "/", depth + 1)

    yield from visit(directory, "", 0)
