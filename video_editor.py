import yt_dlp

def download_video(url, output_path='.'):
    """
    Downloads a single YouTube video.
    """
    ydl_opts = {
        'outtmpl': f'{output_path}/%(title)s.%(ext)s',
        'http_headers': {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.36'
        }
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])

def download_videos(urls, output_path='.'):
    """
    Downloads multiple YouTube videos.
    """
    for url in urls:
        download_video(url, output_path)

import ffmpeg
import sys

def trim_video_start(input_path, output_path, duration=5):
    """
    Removes the first `duration` seconds of a video.
    """
    input_stream = ffmpeg.input(input_path)
    video_stream = input_stream.video.trim(start=duration)
    audio_stream = input_stream.audio.filter('atrim', start=duration)
    output = ffmpeg.output(video_stream, audio_stream, output_path)
    output.run(overwrite_output=True)

def change_speed(input_path, output_path, speed_factor=1.1):
    """
    Changes the speed of a video.
    """
    input_stream = ffmpeg.input(input_path)
    video_stream = input_stream.video.filter('setpts', f'PTS/{speed_factor}')
    audio_stream = input_stream.audio.filter('atempo', speed_factor)
    output = ffmpeg.output(video_stream, audio_stream, output_path)
    output.run(overwrite_output=True)

def apply_filter(input_path, output_path, filter_name):
    """
    Applies a filter to a video.
    Supported filters: 'sepia', 'grayscale'
    """
    input_stream = ffmpeg.input(input_path)
    video_stream = input_stream.video
    if filter_name == 'sepia':
        video_stream = video_stream.filter(
            'colorchannelmixer',
            rr=0.393, rg=0.769, rb=0.189,
            gr=0.349, gg=0.686, gb=0.168,
            br=0.272, bg=0.534, bb=0.131
        )
    elif filter_name == 'grayscale':
        video_stream = video_stream.filter('format', 'gray')
    else:
        print(f"Filter '{filter_name}' not supported.", file=sys.stderr)
        return

    output = ffmpeg.output(video_stream, input_stream.audio, output_path)
    output.run(overwrite_output=True)

def complex_cut(input_path, output_path):
    """
    Removes 2 seconds of video every 10 seconds after the first 10 seconds.
    """
    try:
        probe = ffmpeg.probe(input_path)
        duration = float(probe['format']['duration'])
    except (ffmpeg.Error, KeyError, IndexError) as e:
        print(f"Error getting video duration: {e}", file=sys.stderr)
        return

    segment_times = []
    # Keep the first 10 seconds
    segment_times.append((0, 10))

    current_pos = 10.0
    while current_pos < duration:
        start_next_segment = current_pos + 2
        end_next_segment = start_next_segment + 10

        if start_next_segment < duration:
            segment_times.append((start_next_segment, min(end_next_segment, duration)))

        current_pos = end_next_segment

    input_stream = ffmpeg.input(input_path)

    split_videos = input_stream.video.split()
    split_audios = input_stream.audio.asplit()

    trimmed_videos = []
    trimmed_audios = []

    for i, (start, end) in enumerate(segment_times):
        trimmed_videos.append(
            split_videos[i].trim(start=start, end=end).setpts('PTS-STARTPTS')
        )
        trimmed_audios.append(
            split_audios[i].filter('atrim', start=start, end=end).filter('asetpts', 'PTS-STARTPTS')
        )

    if not trimmed_videos:
        print("No segments to process.", file=sys.stderr)
        return

    concatenated_video = ffmpeg.concat(*trimmed_videos, v=1, a=0)
    concatenated_audio = ffmpeg.concat(*trimmed_audios, v=0, a=1)

    ffmpeg.output(concatenated_video, concatenated_audio, output_path).run(overwrite_output=True)


# Placeholder for transitions
def add_transitions(input_path, output_path):
    """
    Adds transitions to a video.
    (This is a placeholder and needs to be implemented)
    """
    print("Transitions feature is not yet implemented.")
    # This would involve splitting the video, creating transition effects,
    # and concatenating everything back together.
    # For example, using the xfade filter.
    pass


def encode_for_tiktok(input_path, output_path):
    """
    Encodes a video for TikTok.
    """
    (
        ffmpeg
        .input(input_path)
        .output(
            output_path,
            vcodec='libx264',
            acodec='aac',
            vf='scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1',
            video_bitrate='2M',
            audio_bitrate='128k',
            r=30,
            f='mp4'
        )
        .run(overwrite_output=True)
    )

import argparse
import os
import tempfile
import shutil

def main():
    parser = argparse.ArgumentParser(description='A powerful video editor and downloader.')
    parser.add_argument('--url', help='YouTube URL to download. If used, --input-file is ignored.')
    parser.add_argument('--input-file', help='Path to a local video file to edit.')
    parser.add_argument('--output-file', required=True, help='Path to the output file.')

    # Editing options
    parser.add_argument('--trim-start', type=int, help='Duration in seconds to remove from the beginning.')
    parser.add_argument('--speed', type=float, help='Speed factor (e.g., 1.1).')
    parser.add_argument('--filter', choices=['sepia', 'grayscale'], help='Name of the filter to apply.')
    parser.add_argument('--complex-cut', action='store_true', help='Enable the complex cutting feature.')
    parser.add_argument('--tiktok-encode', action='store_true', help='Encode the final video for TikTok.')

    args = parser.parse_args()

    if not args.url and not args.input_file:
        parser.error('Either --url or --input-file must be specified.')

    temp_files = []

    try:
        if args.url:
            print(f"Downloading video from {args.url}...")
            # yt-dlp doesn't give us a predictable filename, so we download to a temp dir
            temp_dir = tempfile.mkdtemp()
            temp_files.append(temp_dir) # a bit of a hack to clean it up
            download_video(args.url, temp_dir)
            # Find the downloaded file
            downloaded_files = os.listdir(temp_dir)
            if not downloaded_files:
                print("Error: Failed to download video.", file=sys.stderr)
                return
            current_input = os.path.join(temp_dir, downloaded_files[0])
        else:
            current_input = args.input_file


        def get_temp_output():
            fd, path = tempfile.mkstemp(suffix='.mp4')
            os.close(fd)
            temp_files.append(path)
            return path

        if args.trim_start:
            print(f"Trimming first {args.trim_start} seconds...")
            temp_output = get_temp_output()
            trim_video_start(current_input, temp_output, args.trim_start)
            current_input = temp_output

        if args.complex_cut:
            print("Applying complex cut...")
            temp_output = get_temp_output()
            complex_cut(current_input, temp_output)
            current_input = temp_output

        if args.speed:
            print(f"Changing speed to {args.speed}x...")
            temp_output = get_temp_output()
            change_speed(current_input, temp_output, args.speed)
            current_input = temp_output

        if args.filter:
            print(f"Applying {args.filter} filter...")
            temp_output = get_temp_output()
            apply_filter(current_input, temp_output, args.filter)
            current_input = temp_output

        final_output_path = args.output_file
        if args.tiktok_encode:
            print("Encoding for TikTok...")
            # If no other edits were made, we still need a final output path
            if current_input == args.input_file or (args.url and current_input.startswith(temp_dir)):
                 temp_output = get_temp_output() # use a temp file before the final encode
                 shutil.copy(current_input, temp_output)
                 current_input = temp_output

            encode_for_tiktok(current_input, final_output_path)
        else:
             shutil.move(current_input, final_output_path)

        print(f"Video saved to {final_output_path}")

    finally:
        # Cleanup temp files
        for path in temp_files:
            if os.path.isfile(path):
                os.remove(path)
            elif os.path.isdir(path):
                shutil.rmtree(path)


if __name__ == '__main__':
    main()
