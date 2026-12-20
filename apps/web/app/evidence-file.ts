export async function encodeEvidence(file: File) {
  if (!/\.(pdf|png|jpe?g|txt)$/i.test(file.name))
    throw Error("Choose a PDF, PNG, JPG or text file.");
  if (!file.size || file.size > 524288)
    throw Error("Choose a file between 1 byte and 512 KiB.");
  let data = "";
  const bytes = new Uint8Array(await file.arrayBuffer());
  for (let i = 0; i < bytes.length; i += 8192)
    data += String.fromCharCode(...bytes.subarray(i, i + 8192));
  const dot = file.name.lastIndexOf(".");
  const name =
    file.name
      .slice(0, dot)
      .replace(/[^a-zA-Z0-9 _()-]/g, "_")
      .trim()
      .slice(0, 90) || "evidence";
  return {
    file_name: name + file.name.slice(dot).toLowerCase(),
    content: btoa(data),
  };
}
