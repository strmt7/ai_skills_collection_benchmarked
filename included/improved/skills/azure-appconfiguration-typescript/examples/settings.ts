import type { AppConfigurationClient, ConfigurationSetting } from "@azure/app-configuration";

// Pass a complete setting read from the same store. Do not mix projections or cached labels.
function version(current: ConfigurationSetting): string {
  const etag = current.etag;
  if (!etag?.trim() || etag.trim() === "*") {
    throw new Error("A concrete version from a full read is required");
  }
  if (current.contentType !== "text/plain") {
    throw new Error("Expected a text/plain setting");
  }
  return etag;
}

export async function refresh(
  client: AppConfigurationClient,
  current: ConfigurationSetting,
): Promise<ConfigurationSetting> {
  const result = await client.getConfigurationSetting(
    { key: current.key, label: current.label, etag: version(current) },
    { onlyIfChanged: true },
  );
  if (result.statusCode === 304) return current;
  version(result);
  return result;
}

export async function replaceText(
  client: AppConfigurationClient,
  current: ConfigurationSetting,
  value: string,
): Promise<ConfigurationSetting> {
  const { key, label, tags, contentType } = current;
  return client.setConfigurationSetting(
    { key, label, tags, contentType, value, etag: version(current) },
    { onlyIfUnchanged: true },
  );
}
