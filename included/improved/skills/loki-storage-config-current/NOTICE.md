# Source and attribution

The upstream Loki skill and generator come from `akin-ozer/cc-devops-skills`
v1.0.0 at `7fe7595e4512f8ce43dcf956aa5190b96d627dd1` under Apache License 2.0.
The original bytes are included with the [guide](provenance/original-SKILL.md)
and [generator](provenance/original-generate_config.py). [Publisher license](https://github.com/akin-ozer/cc-devops-skills/blob/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/LICENSE)

The collection revised the generator to preserve explicit zero log retention,
reject negative retention before writing, set a default compactor delete-request
store, preserve the metadata database preferences, and place query settings
under the Loki 3.7 configuration keys.
