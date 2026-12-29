import { ImageResponse } from "next/og";

export const alt = "Ceylon Bellezza: book salons across Sri Lanka";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", justifyContent: "center", padding: 96, background: "#152622", color: "white" }}>
        <div style={{ display: "flex", fontSize: 104, fontWeight: 600 }}>
          Ceylon<span style={{ color: "#c9a55c", marginLeft: 28 }}>Bellezza</span>
        </div>
        <div style={{ display: "flex", marginTop: 24, fontSize: 42, opacity: 0.8 }}>Book salons across Sri Lanka</div>
      </div>
    ),
    size
  );
}
