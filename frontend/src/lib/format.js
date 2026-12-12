export function formatBytes(bytes) {
  if (!bytes || bytes < 0) {
    return "—";
  }

  const units = ["B", "KB", "MB", "GB"];
  let value = bytes;
  let unit = 0;

  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }

  return `${value.toFixed(value >= 10 || unit === 0 ? 0 : 1)} ${units[unit]}`;
}

export function truncateMiddle(value, max = 42) {
  if (!value || value.length <= max) {
    return value;
  }

  const head = Math.ceil((max - 3) / 2);
  const tail = Math.floor((max - 3) / 2);

  return `${value.slice(0, head)}...${value.slice(-tail)}`;
}
