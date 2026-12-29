/** Hands the visitor a file, as if they had followed a download link. */
export function saveFile(content: Blob, name: string): void {
  const url = URL.createObjectURL(content);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const jsonFile = (data: unknown) => new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
