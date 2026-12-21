# Index manifest

Use a UTF-8 JSON object with a project `title`. A `summary` appears as a
blockquote. `details` adds short paragraphs before the link sections. Section
and entry order follow the manifest. The title alone can produce a valid index.
[llms.txt proposal](https://llmstxt.org/)

```json
{
  "title": "Example project",
  "summary": "Tools for validating a catalog checkout.",
  "details": ["Use the locked development environment."],
  "sections": [
    {
      "title": "Start here",
      "links": [
        {
          "label": "Contributor guide",
          "url": "./wiki/contributing.md",
          "description": "Prepare a local checkout and run its validation.",
          "source": "wiki/contributing.md"
        }
      ]
    }
  ]
}
```

Write the project title, section titles and link labels as ordinary text.
The renderer escapes Markdown punctuation in those names. For example,
`List<T>` stays visible and `*args` keeps its asterisk. Page bodies in the
expanded export retain their own Markdown. Review the short index and
expanded export separately.

Set `url` to a relative documentation path or an absolute HTTP or HTTPS URL.
Put the manifest beside the planned output. The formatter checks relative routes
from that directory. Check published URLs separately. Text fields use one line each. The formatter caps the
manifest at 1 MiB and the expanded local source input at 4 MiB.

Capture the UTF-8 output in a draft file before installation. For `--full`,
`source` is a local Markdown path relative to the manifest directory. Local
pages render inside `<doc>` blocks. Their leading YAML frontmatter is removed
when it has matching delimiters. Keep URLs without local source files as links.
[CommonMark syntax](https://commonmark.org/help/)
