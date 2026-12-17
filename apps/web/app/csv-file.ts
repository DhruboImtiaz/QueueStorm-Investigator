export async function readCsvFile(input: File): Promise<string> {
  if (input.size > 1024 * 1024) throw Error("Choose a CSV up to 1 MiB.");
  const bytes = await input.arrayBuffer();
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    throw Error("Save the file as UTF-8 CSV and try again.");
  }
}
