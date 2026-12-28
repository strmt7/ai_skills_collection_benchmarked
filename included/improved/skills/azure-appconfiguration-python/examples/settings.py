"""Two operations for a full text/plain setting read from one Azure App Configuration store."""

from azure.appconfiguration import AzureAppConfigurationClient, ConfigurationSetting
from azure.core import MatchConditions


def _version(current: ConfigurationSetting) -> str:
    version = current.etag
    if not version or not version.strip() or version.strip() == "*":
        raise ValueError("A concrete version from a full read is required")
    if current.content_type != "text/plain":
        raise ValueError("Expected a text/plain setting")
    return version


def refresh(client: AzureAppConfigurationClient, current: ConfigurationSetting) -> ConfigurationSetting:
    """Reuse the cached representation only on a conditional not-modified response."""
    changed = client.get_configuration_setting(
        key=current.key, label=current.label, etag=_version(current), match_condition=MatchConditions.IfModified
    )
    if changed is None:
        return current
    _version(changed)
    return changed


def replace_text(
    client: AzureAppConfigurationClient, current: ConfigurationSetting, value: str
) -> ConfigurationSetting:
    """Preserve metadata and let a failed precondition reach the caller without overwriting its cache."""
    version = _version(current)
    replacement = ConfigurationSetting(
        key=current.key, label=current.label, content_type=current.content_type, tags=current.tags, value=value
    )
    return client.set_configuration_setting(replacement, etag=version, match_condition=MatchConditions.IfNotModified)
