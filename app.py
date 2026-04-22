from __future__ import annotations

from io import BytesIO
import re
from typing import List, Sequence, Tuple

import streamlit as st
from PIL import Image, ImageOps

SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}
DEFAULT_HOLD_DURATION_MS = 6000
DEFAULT_TRANSITION_DURATION_MS = 60
DEFAULT_FADE_STEPS = 9


def natural_sort_key(name: str) -> Tuple[object, ...]:
    """Return a natural sort key for filenames.

    Parameters
    ----------
    name : str
        Filename to convert into natural-sort components.

    Returns
    -------
    tuple[object, ...]
        Sort key that compares numeric chunks as numbers.
    """
    parts = re.split(r"(\d+)", name.lower())
    return tuple(int(part) if part.isdigit() else part for part in parts)


def sort_uploaded_files(uploaded_files: Sequence[object], sorting_mode: str) -> List[object]:
    """Return uploaded files sorted according to the selected mode.

    Parameters
    ----------
    uploaded_files : Sequence[object]
        Uploaded image files.
    sorting_mode : str
        Sorting mode: "natural" or "alphabetical".

    Returns
    -------
    list[object]
        Sorted uploaded file objects.
    """
    if sorting_mode == "alphabetical":
        return sorted(uploaded_files, key=lambda f: f.name.lower())
    return sorted(uploaded_files, key=lambda f: natural_sort_key(f.name))


def get_target_size(images: Sequence[Image.Image], strategy: str) -> Tuple[int, int]:
    """Compute a standardized frame size.

    Parameters
    ----------
    images : Sequence[Image.Image]
        Loaded PIL images.
    strategy : str
        Standardization strategy. One of "none", "crop", or "pad".

    Returns
    -------
    tuple[int, int]
        Target width and height.
    """
    widths = [img.width for img in images]
    heights = [img.height for img in images]

    if strategy == "crop":
        return min(widths), min(heights)
    if strategy == "pad":
        return max(widths), max(heights)

    return images[0].width, images[0].height


def standardize_frame(image: Image.Image, target_size: Tuple[int, int], strategy: str) -> Image.Image:
    """Standardize one frame to the target size.

    Parameters
    ----------
    image : Image.Image
        Source frame.
    target_size : tuple[int, int]
        Target frame width and height.
    strategy : str
        Standardization strategy. One of "none", "crop", or "pad".

    Returns
    -------
    Image.Image
        Processed frame in RGBA mode.
    """
    if strategy == "none":
        return image.convert("RGBA")

    if strategy == "crop":
        return ImageOps.fit(image.convert("RGBA"), target_size, method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))

    # "pad": preserve full content and pad to common canvas size.
    rgba = image.convert("RGBA")
    background = Image.new("RGBA", target_size, (255, 255, 255, 0))
    x = (target_size[0] - rgba.width) // 2
    y = (target_size[1] - rgba.height) // 2
    background.paste(rgba, (x, y), rgba)
    return background


def add_fade_transition(
    frame_a: Image.Image,
    frame_b: Image.Image,
    fade_steps: int,
) -> List[Image.Image]:
    """Create intermediate fade frames between two images.

    Parameters
    ----------
    frame_a : Image.Image
        Start frame.
    frame_b : Image.Image
        End frame.
    fade_steps : int
        Number of intermediate frames.

    Returns
    -------
    list[Image.Image]
        Fade transition frames.
    """
    if fade_steps <= 0:
        return []

    blended = []
    for step in range(1, fade_steps + 1):
        alpha = step / (fade_steps + 1)
        blended.append(Image.blend(frame_a, frame_b, alpha))
    return blended


def build_gif_timeline(
    images: Sequence[Image.Image],
    standardization_strategy: str,
    enable_fade: bool,
    fade_steps: int,
    hold_duration_ms: int,
    transition_duration_ms: int,
    wrap_transition: bool,
) -> Tuple[List[Image.Image], List[int]]:
    """Build final frame sequence and durations for GIF export.

    Parameters
    ----------
    images : Sequence[Image.Image]
        Loaded source images.
    standardization_strategy : str
        Strategy for size standardization.
    enable_fade : bool
        Whether to insert fade transitions.
    fade_steps : int
        Number of fade frames between each pair.
    hold_duration_ms : int
        Duration for each key image frame.
    transition_duration_ms : int
        Duration for each transition frame.
    wrap_transition : bool
        Whether to transition from last image back to first image.

    Returns
    -------
    tuple[list[Image.Image], list[int]]
        Final frame sequence and per-frame duration list.
    """
    target_size = get_target_size(images, standardization_strategy)
    prepared = [standardize_frame(img, target_size, standardization_strategy) for img in images]

    if len(prepared) == 1:
        return [prepared[0]], [hold_duration_ms]

    result: List[Image.Image] = []
    durations: List[int] = []

    transition_count = len(prepared) if wrap_transition else len(prepared) - 1
    for index in range(len(prepared)):
        current_frame = prepared[index]
        result.append(current_frame)
        durations.append(hold_duration_ms)

        if not enable_fade or fade_steps <= 0:
            continue

        if index >= transition_count:
            continue

        if wrap_transition:
            next_frame = prepared[(index + 1) % len(prepared)]
        else:
            if index >= len(prepared) - 1:
                continue
            next_frame = prepared[index + 1]

        transition_frames = add_fade_transition(current_frame, next_frame, fade_steps)
        result.extend(transition_frames)
        durations.extend([transition_duration_ms] * len(transition_frames))

    return result, durations


def render_gif_bytes(frames: Sequence[Image.Image], durations_ms: Sequence[int], loop: int) -> bytes:
    """Render frame sequence as animated GIF bytes.

    Parameters
    ----------
    frames : Sequence[Image.Image]
        Frames to save.
    durations_ms : Sequence[int]
        Duration list for each frame in milliseconds.
    loop : int
        GIF loop behavior. Use 0 for infinite loop.

    Returns
    -------
    bytes
        GIF bytes for download/preview.
    """
    if len(frames) != len(durations_ms):
        raise ValueError("frames and durations_ms must have the same length")

    palette_frames = [frame.convert("P", palette=Image.Palette.ADAPTIVE) for frame in frames]
    output = BytesIO()
    palette_frames[0].save(
        output,
        format="GIF",
        save_all=True,
        append_images=palette_frames[1:],
        duration=list(durations_ms),
        loop=loop,
        optimize=False,
        disposal=2,
    )
    return output.getvalue()


def get_upload_images(uploaded_files: Sequence[object], sorting_mode: str) -> List[Image.Image]:
    """Load uploaded files sorted by filename.

    Parameters
    ----------
    uploaded_files : Sequence[UploadedFile]
        Uploaded image files from Streamlit.

    Returns
    -------
    list[Image.Image]
        Loaded PIL images sorted by filename.
    """
    sorted_files = sort_uploaded_files(uploaded_files, sorting_mode)
    images: List[Image.Image] = []
    for file in sorted_files:
        file.seek(0)
        images.append(Image.open(file).convert("RGBA"))
    return images


def app() -> None:
    """Run the Streamlit GIF generator UI."""
    st.set_page_config(page_title="Simple GIF Generator", page_icon="GIF", layout="centered")
    st.title("Simple GIF Generator")
    st.caption("Upload images, sort by filename, and generate a smooth animated GIF.")

    uploaded_files = st.file_uploader(
        "Upload images",
        type=[ext.lstrip(".") for ext in sorted(SUPPORTED_EXTENSIONS)],
        accept_multiple_files=True,
        help="Files are processed temporarily and sorted by filename before GIF generation.",
    )

    sorting_label = st.selectbox(
        "Sorting mode",
        options=["Natural (1, 2, 3, ... 10)", "Alphabetical (1, 10, 11, 2)"],
        index=0,
        help="Choose how filenames are ordered before building the GIF.",
    )
    sorting_mode = "natural" if sorting_label.startswith("Natural") else "alphabetical"

    if uploaded_files:
        sorted_names = [file.name for file in sort_uploaded_files(uploaded_files, sorting_mode)]
        with st.expander("Sorted input order", expanded=False):
            for idx, name in enumerate(sorted_names, start=1):
                st.write(f"{idx}. {name}")

    col1, col2, col3 = st.columns(3)
    with col1:
        hold_duration_ms = st.slider(
            "Key frame hold (ms)",
            min_value=200,
            max_value=12000,
            value=DEFAULT_HOLD_DURATION_MS,
            step=100,
            help="How long each main image stays visible.",
        )
    with col2:
        transition_duration_ms = st.slider(
            "Transition frame (ms)",
            min_value=20,
            max_value=1000,
            value=DEFAULT_TRANSITION_DURATION_MS,
            step=10,
            help="How long each fade step lasts.",
        )
    with col3:
        loop_mode = st.selectbox("Loop", options=["Infinite", "Play once"], index=0)

    strategy_label = st.selectbox(
        "Auto size standardization",
        options=["None", "Center crop to common size", "Pad to common size"],
        index=1,
        help="Crop uses the smallest common size. Pad keeps full image and adds transparent margins.",
    )
    strategy_map = {
        "None": "none",
        "Center crop to common size": "crop",
        "Pad to common size": "pad",
    }
    standardization_strategy = strategy_map[strategy_label]

    enable_fade = st.checkbox("Enable fade transition", value=True)
    fade_steps = 0
    if enable_fade:
        fade_steps = st.slider(
            "Fade transition frames",
            min_value=1,
            max_value=20,
            value=DEFAULT_FADE_STEPS,
            step=1,
            help="Higher values create softer crossfades, but increase total frame count.",
        )

    wrap_transition = st.checkbox("Crossfade last image into first", value=True)

    default_output_name = "output.gif"
    output_name = st.text_input("Output filename", value=default_output_name)

    if st.button("Generate GIF", type="primary"):
        if not uploaded_files:
            st.error("Please upload at least one image.")
            return

        frames = get_upload_images(uploaded_files, sorting_mode)

        built_frames, built_durations = build_gif_timeline(
            images=frames,
            standardization_strategy=standardization_strategy,
            enable_fade=enable_fade,
            fade_steps=fade_steps,
            hold_duration_ms=hold_duration_ms,
            transition_duration_ms=transition_duration_ms,
            wrap_transition=wrap_transition,
        )

        clean_output_name = output_name.strip() or default_output_name
        if not clean_output_name.lower().endswith(".gif"):
            clean_output_name += ".gif"

        loop = 0 if loop_mode == "Infinite" else 1
        gif_bytes = render_gif_bytes(built_frames, built_durations, loop=loop)

        st.success("GIF created successfully.")
        st.info(f"Frames used: {len(built_frames)}")
        st.image(gif_bytes, caption="Generated GIF preview")
        st.download_button("Download GIF", data=gif_bytes, file_name=clean_output_name, mime="image/gif")


if __name__ == "__main__":
    app()
