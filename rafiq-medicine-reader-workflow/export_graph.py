"""Export the compiled Medicine Reader LangGraph to Mermaid (.mmd) and PNG (.png)."""

from pathlib import Path

from graph import medicine_graph


def main() -> None:
    out_dir = Path(__file__).resolve().parent
    drawable = medicine_graph.get_graph()

    mmd_path = out_dir / "workflow.mmd"
    mmd_path.write_text(drawable.draw_mermaid(), encoding="utf-8")
    print(f"Wrote {mmd_path}")

    png_path = out_dir / "workflow.png"
    try:
        png_bytes = drawable.draw_mermaid_png()
        png_path.write_bytes(png_bytes)
        print(f"Wrote {png_path}")
    except Exception as exc:
        print(f"Skipped workflow.png ({type(exc).__name__}: {exc})")


if __name__ == "__main__":
    main()
