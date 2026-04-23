# Simple GIF Generator

A simple and intuitive Streamlit app to generate animated GIF files from uploaded images.

[Click here](https://gif-generator.streamlit.app/) to test the app directly on Streamlit.

## Features

- Uploads image files directly in the browser
- Sorts images by filename
- Supports two sorting modes:
  - Natural: `1, 2, 3, ... 10`
  - Alphabetical: `1, 10, 11, 2`
- Configures GIF speed (frame duration)
- Optional fade transition between images
- Auto size standardization:
  - Center crop to a common size
  - Pad to a common size
- Optional crossfade from last image to first image
- Processes files temporarily and offers direct GIF download

Default quality-focused configuration:
- Center crop to common size
- Fade transition enabled
- 9 fade transition frames
- 6000 ms key frame hold
- 60 ms transition frame duration
- Last-to-first crossfade enabled

## Supported Input Formats

- PNG, JPG, JPEG, BMP, WEBP, TIF, TIFF

## Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Usage

1. Upload images in the app.
2. Choose a sorting mode for filenames.
3. Set key frame hold, transition frame duration, and loop mode.
4. Choose a size standardization mode.
5. Optionally tune fade transition and last-to-first crossfade.
6. Set output filename.
7. Click **Generate GIF** and download the result.
