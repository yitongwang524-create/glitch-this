#!/usr/bin/env python3
import argparse
import os
from datetime import datetime
from pathlib import Path
from time import time
from typing import Dict

import numpy as np
from PIL import Image
from glitch_this import ImageGlitcher


def read_version() -> str:
    with open(version_filepath, 'r') as version_file:
        content = version_file.read()
    return content.strip()


def write_version(version: str):
    with open(version_filepath, 'w') as version_file:
        version_file.write(version + '\n')


def is_expired(filepath: str) -> bool:
    # Check if the file has been created 2 weeks prior
    file_creation = datetime.fromtimestamp(os.stat(filepath).st_mtime)
    now = datetime.now()
    return (now - file_creation).days > 14


def is_latest(version: str) -> bool:
    # Check pypi for the latest version number
    from urllib import request
    import json
    if os.path.isfile(version_filepath) and not is_expired(version_filepath):
        # If a version log already exists and it's not more than 14 days old
        latest_version = read_version()
    else:
        # Either version log does not exist or is outdated
        try:
            contents = request.urlopen(
                'https://pypi.org/pypi/glitch-this/json').read()
        except:
            # Connection issue
            # Silenty return True, update check failed
            return True
        data = json.loads(contents)
        latest_version = data['info']['version']
        write_version(latest_version)

    print(f'Current version: {version} | Latest version: {latest_version}')
    return version == latest_version


def get_help(glitch_min: float, glitch_max: float) -> Dict:
    help_text = dict()
    help_text['path'] = 'Relative or Absolute string path to source image'
    help_text['level'] = f'Number between {glitch_min} and {glitch_max}, inclusive, representing amount of glitchiness'
    help_text['color'] = 'Include if you want to add color offset'
    help_text['scan'] = 'Include if you want to add scan lines effect\nDefaults to False'
    help_text['seed'] = 'Set a random seed for generating similar images across runs'
    help_text['gif'] = 'Include if you want output to be a GIF'
    help_text['frames'] = 'Number of frames to include in output GIF, default - 23'
    help_text['step'] = 'Glitch every step\'th frame of output GIF, default - 1 (every frame)'
    help_text['increment'] = 'Increment glitch_amount by given value after glitching every frame of output GIF'
    help_text['cycle'] = f'Include if glitch_amount should be cycled back to {glitch_min} or {glitch_max} if it over/underflows'
    help_text['duration'] = 'How long to display each frame (in centiseconds), default - 200'
    help_text['relative_duration'] = 'Multiply given value to input GIF\'s original duration and use that as duration'
    help_text['loop'] = 'How many times the glitched GIF should loop, default - 0 (infinite loop)'
    help_text['inputgif'] = 'Include if input image is GIF'
    help_text['force'] = 'Forcefully overwrite output file'
    help_text['out'] = 'Explcitly supply full/relative path to output file'
    help_text["output_frames"] = "Output individual frames of the glitched GIF as separate images"
    help_text['batch'] = 'Batch process all images in the specified directory'
    help_text['outdir'] = 'Output directory for batch processing results'
    help_text['merge'] = 'Merge all images in directory into one (horizontal/vertical/grid/overlay)'
    help_text['merge_mode'] = 'Merge mode: horizontal, vertical, grid, overlay'

    return help_text


def process_single_image(src_img_path: str, glitch_level: float, args, glitcher: ImageGlitcher, out_path: str = None) -> str:
    """处理单张图片，返回输出文件路径"""
    # Set up full_path, for output saving location
    if out_path is None:
        out_path, out_file = os.path.split(Path(src_img_path))
    else:
        out_file = os.path.basename(src_img_path)

    out_filename, out_fileex = out_file.rsplit('.', 1)
    out_filename = 'glitched_' + out_filename

    # Output file extension should be '.gif' if output file is going to be a gif
    if args.gif:
        out_fileex = "gif"
    elif args.output_frames:
        out_fileex = "png"
    else:
        out_fileex = out_fileex

    if args.outfile:
        # If output file path is already given
        # Overwrite the previous values
        out_path_temp, out_file = os.path.split(Path(args.outfile))
        if out_path_temp != "" and not os.path.exists(out_path_temp):
            raise Exception("Given outfile path, " +
                            out_path_temp + ", does not exist")
        # The extension in user provided outfile path is ignored
        out_filename = out_file.rsplit(".", 1)[0]

    # Now create the full path
    full_path = os.path.join(out_path, f"{out_filename}.{out_fileex}")

    # If output type is frames, we need to check if files exist for each frame
    if args.output_frames:
        for i in range(args.frames):
            frame_path = os.path.join(
                out_path, (f"{out_filename}_{i}.{out_fileex}"))
            if os.path.exists(frame_path) and not args.force:
                raise Exception(
                    frame_path + " already exists\nCannot overwrite "
                    "existing file unless -f or --force is included\nProgram Aborted"
                )
    else:
        if os.path.exists(full_path) and not args.force:
            raise Exception(
                full_path + " already exists\nCannot overwrite "
                "existing file unless -f or --force is included\nProgram Aborted"
            )

    # Glitch the image
    t0 = time()
    if not args.input_gif:
        # Get glitched image or GIF (from image)
        glitch_img = glitcher.glitch_image(src_img_path, glitch_level,
                                           glitch_change=args.increment,
                                           cycle=args.cycle,
                                           scan_lines=args.scan_lines,
                                           color_offset=args.color,
                                           seed=args.seed,
                                           gif=args.gif,
                                           frames=args.frames,
                                           step=args.step)
    else:
        # Get glitched image or GIF (from GIF)
        glitch_img, src_duration, args.frames = glitcher.glitch_gif(src_img_path, glitch_level,
                                                                    glitch_change=args.increment,
                                                                    cycle=args.cycle,
                                                                    scan_lines=args.scan_lines,
                                                                    color_offset=args.color,
                                                                    seed=args.seed,
                                                                    step=args.step)
        # Set args.gif to true if it isn't already in this case
        args.gif = True
        # Set args.duration to src_duration * relative duration, if one was given
        args.duration = args.duration if not args.rel_duration else int(
            args.rel_duration * src_duration)
    t1 = time()
    # End of glitching
    t2 = time()
    # Save the image
    if not args.gif:
        glitch_img.save(full_path, compress_level=3)
        t3 = time()
        print(f'  Glitched Image saved in "{full_path}"')
    elif not args.output_frames:
        glitch_img[0].save(
            full_path,
            format="GIF",
            append_images=glitch_img[1:],
            save_all=True,
            duration=args.duration,
            loop=args.loop,
            compress_level=3,
        )
        t3 = time()
        print(
            f'  Glitched GIF saved in "{full_path}"\n    Frames = {args.frames}, Duration = {args.duration}, Loop = {args.loop}'
        )
    else:
        for i, frame in enumerate(glitch_img):
            frame_path = os.path.join(
                out_path, (f"{out_filename}_{i}.{out_fileex}"))
            frame.save(frame_path, compress_level=3)
        t3 = time()
        print(f'  Glitched frames saved in "{out_filename}_*.png"')

    print(f"    Time taken: {t3 - t0}")
    return full_path


def main():
    glitch_min, glitch_max = 0.1, 10.0
    current_version = ImageGlitcher.__version__
    help_text = get_help(glitch_min, glitch_max)
    # Add commandline arguments parser
    argparser = argparse.ArgumentParser(description='glitch_this: Glitchify images and GIFs, with highly customizable options!\n\n'
                                        '* Website: https://github.com/TotallyNotChase/glitch-this \n'
                                        f'* Version: {current_version}\n'
                                        '* Changelog: https://github.com/TotallyNotChase/glitch-this/blob/master/CHANGELOG.md',
                                        formatter_class=argparse.RawTextHelpFormatter)
    argparser.add_argument('--version', action='version',
                           version=f'glitch_this {current_version}')
    argparser.add_argument('src_img_path', metavar='Image_Path', type=str,
                           help=help_text['path'])
    argparser.add_argument('glitch_level', metavar='Glitch_Level', type=float,
                           help=help_text['level'])
    argparser.add_argument('-c', '--color', dest='color', action='store_true',
                           help=help_text['color'])
    argparser.add_argument('-s', '--scan', dest='scan_lines', action='store_true',
                           help=help_text['scan'])
    argparser.add_argument('-g', '--gif', dest='gif', action='store_true',
                           help=help_text['gif'])
    argparser.add_argument('-ig', '--inputgif', dest='input_gif', action='store_true',
                           help=help_text['inputgif'])
    argparser.add_argument('-f', '--force', dest='force', action='store_true',
                           help=help_text['force'])
    argparser.add_argument('-sd', '--seed', dest='seed', metavar='Seed', type=float, default=None,
                           help=help_text['seed'])
    argparser.add_argument('-fr', '--frames', dest='frames', metavar='Frames', type=int, default=23,
                           help=help_text['frames'])
    argparser.add_argument('-st', '--step', dest='step', metavar='Step', type=int, default=1,
                           help=help_text['step'])
    argparser.add_argument('-i', '--increment', dest='increment', metavar='Increment', type=float, default=0.0,
                           help=help_text['increment'])
    argparser.add_argument('-cy', '--cycle', dest='cycle', action='store_true',
                           help=help_text['cycle'])
    argparser.add_argument('-d', '--duration', dest='duration', metavar='Duration', type=int, default=200,
                           help=help_text['duration'])
    argparser.add_argument('-rd', '--relative_duration', dest='rel_duration', metavar='Relative_Duration', type=float,
                           help=help_text['relative_duration'])
    argparser.add_argument('-l', '--loop', dest='loop', metavar='Loop_Count', type=int, default=0,
                           help=help_text['loop'])
    argparser.add_argument('-o', '--outfile', dest='outfile', metavar='Outfile_path', type=str,
                           help=help_text['out'])
    argparser.add_argument("-of", "--output-frames", dest="output_frames",
                           action="store_true", help=help_text["output_frames"])
    argparser.add_argument("-b", "--batch", dest="batch", action="store_true",
                           help=help_text['batch'])
    argparser.add_argument("-od", "--outdir", dest="outdir", metavar='Outdir_Path', type=str,
                           help=help_text['outdir'])
    argparser.add_argument("-m", "--merge", dest="merge", action="store_true",
                           help=help_text['merge'])
    argparser.add_argument("-mm", "--merge-mode", dest="merge_mode", metavar='Merge_Mode', type=str,
                           default="overlay", help=help_text['merge_mode'])
    args = argparser.parse_args()

    # Sanity check inputs
    if not args.duration > 0:
        raise ValueError('Duration must be greater than 0')
    if not args.loop >= 0:
        raise ValueError('Loop must be greater than or equal to 0')
    if not args.frames > 0:
        raise ValueError('Frames must be greater than 0')

    # Batch processing mode
    if args.batch:
        if not os.path.isdir(args.src_img_path):
            raise FileNotFoundError('Batch mode requires a directory path')
        if args.output_frames and not args.gif:
            raise ValueError("Cannot output frames without GIF output enabled")

        # Get output directory
        if args.outdir:
            if not os.path.exists(args.outdir):
                os.makedirs(args.outdir)
            batch_out_path = args.outdir
        else:
            batch_out_path = args.src_img_path

        # Get all image files in the directory
        supported_extensions = ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.tiff', '.webp')
        image_files = [f for f in os.listdir(args.src_img_path)
                       if f.lower().endswith(supported_extensions)]

        if not image_files:
            raise ValueError(f'No supported image files found in {args.src_img_path}')

        print(f'Batch processing {len(image_files)} images...')

        # Create glitcher
        glitcher = ImageGlitcher()
        version_filepath = os.path.join(glitcher.lib_path, 'version.info')

        success_count = 0
        failed_count = 0

        for img_file in image_files:
            src_path = os.path.join(args.src_img_path, img_file)
            try:
                print(f'Processing: {img_file}')
                process_single_image(src_path, args.glitch_level, args, glitcher, batch_out_path)
                success_count += 1
            except Exception as e:
                print(f'  Failed to process {img_file}: {e}')
                failed_count += 1

        print(f'\nBatch complete: {success_count} succeeded, {failed_count} failed')

        # Let the user know if new version is available
        if not is_latest(current_version):
            print('A new version of "glitch-this" is available. Please consider upgrading via `pip3 install --upgrade glitch-this`')
        return

    # Merge mode
    if args.merge:
        if not os.path.isdir(args.src_img_path):
            raise FileNotFoundError('Merge mode requires a directory path')

        # Get output directory
        if args.outdir:
            if not os.path.exists(args.outdir):
                os.makedirs(args.outdir)
            merge_out_path = args.outdir
        else:
            merge_out_path = args.src_img_path

        # Get all image files in the directory
        supported_extensions = ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.tiff', '.webp')
        image_files = [f for f in os.listdir(args.src_img_path)
                       if f.lower().endswith(supported_extensions) and not f.startswith('glitched_')]

        if not image_files:
            raise ValueError(f'No supported image files found in {args.src_img_path}')

        print(f'Merging {len(image_files)} images...')

        # Load images
        imgs = [Image.open(os.path.join(args.src_img_path, f)).convert('RGB') for f in image_files]
        w, h = imgs[0].size

        # Merge based on mode
        mode = args.merge_mode.lower()
        if mode == 'horizontal':
            # Horizontal
            result = Image.new('RGB', (w * len(imgs), h), (255, 255, 255))
            for i, img in enumerate(imgs):
                result.paste(img, (i * w, 0))
            out_file = 'merged_horizontal.png'

        elif mode == 'vertical':
            # Vertical
            result = Image.new('RGB', (w, h * len(imgs)), (255, 255, 255))
            for i, img in enumerate(imgs):
                result.paste(img, (0, i * h))
            out_file = 'merged_vertical.png'

        elif mode == 'grid':
            # Grid
            import math
            cols = math.ceil(math.sqrt(len(imgs)))
            rows = math.ceil(len(imgs) / cols)
            result = Image.new('RGB', (w * cols, h * rows), (255, 255, 255))
            for i, img in enumerate(imgs):
                row = i // cols
                col = i % cols
                result.paste(img, (col * w, row * h))
            out_file = 'merged_grid.png'

        elif mode == 'overlay':
            # Overlay (crossfade)
            base = np.array(imgs[0], dtype=np.float32)
            alpha = 1.0
            for img in imgs[1:]:
                img_arr = np.array(img, dtype=np.float32)
                base = base * (1 - alpha) + img_arr * alpha
                alpha *= 0.5
            result = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
            out_file = 'merged_overlay.png'

        else:
            raise ValueError(f'Unknown merge mode: {mode}. Use: horizontal, vertical, grid, overlay')

        full_path = os.path.join(merge_out_path, out_file)
        result.save(full_path)
        print(f'Merged image saved: {full_path}')
        return

    # Single image mode
    if not os.path.isfile(args.src_img_path):
        raise FileNotFoundError('No image found at given path')
    if args.output_frames and not args.gif:
        raise ValueError("Cannot output frames without GIF output enabled")

    # Set up full_path, for output saving location
    out_path, out_file = os.path.split(Path(args.src_img_path))
    out_filename, out_fileex = out_file.rsplit('.', 1)
    out_filename = 'glitched_' + out_filename
    # Output file extension should be '.gif' if output file is going to be a gif
    if args.gif:
        out_fileex = "gif"
    elif args.output_frames:
        out_fileex = "png"
    else:
        out_fileex = out_fileex

    if args.outfile:
        # If output file path is already given
        # Overwrite the previous values
        out_path, out_file = os.path.split(Path(args.outfile))
        if out_path != "" and not os.path.exists(out_path):
            raise Exception("Given outfile path, " +
                            out_path + ", does not exist")
        # The extension in user provided outfile path is ignored
        out_filename = out_file.rsplit(".", 1)[0]

    # Now create the full path
    full_path = os.path.join(out_path, f"{out_filename}.{out_fileex}")

    # If output type is frames, we need to check if files exist for each frame
    if args.output_frames:
        for i in range(args.frames):
            frame_path = os.path.join(
                out_path, (f"{out_filename}_{i}.{out_fileex}"))
            if os.path.exists(frame_path) and not args.force:
                raise Exception(
                    frame_path + " already exists\nCannot overwrite "
                    "existing file unless -f or --force is included\nProgram Aborted"
                )
    else:
        if os.path.exists(full_path) and not args.force:
            raise Exception(
                full_path + " already exists\nCannot overwrite "
                "existing file unless -f or --force is included\nProgram Aborted"
            )

    # Actual work begins here
    glitcher = ImageGlitcher()
    version_filepath = os.path.join(glitcher.lib_path, 'version.info')
    t0 = time()
    if not args.input_gif:
        # Get glitched image or GIF (from image)
        glitch_img = glitcher.glitch_image(args.src_img_path, args.glitch_level,
                                           glitch_change=args.increment,
                                           cycle=args.cycle,
                                           scan_lines=args.scan_lines,
                                           color_offset=args.color,
                                           seed=args.seed,
                                           gif=args.gif,
                                           frames=args.frames,
                                           step=args.step)
    else:
        # Get glitched image or GIF (from GIF)
        glitch_img, src_duration, args.frames = glitcher.glitch_gif(args.src_img_path, args.glitch_level,
                                                                    glitch_change=args.increment,
                                                                    cycle=args.cycle,
                                                                    scan_lines=args.scan_lines,
                                                                    color_offset=args.color,
                                                                    seed=args.seed,
                                                                    step=args.step)
        # Set args.gif to true if it isn't already in this case
        args.gif = True
        # Set args.duration to src_duration * relative duration, if one was given
        args.duration = args.duration if not args.rel_duration else int(
            args.rel_duration * src_duration)
    t1 = time()
    # End of glitching
    t2 = time()
    # Save the image
    if not args.gif:
        glitch_img.save(full_path, compress_level=3)
        t3 = time()
        print('Glitched Image saved in "{}"'.format(full_path))
    elif not args.output_frames:
        glitch_img[0].save(
            full_path,
            format="GIF",
            append_images=glitch_img[1:],
            save_all=True,
            duration=args.duration,
            loop=args.loop,
            compress_level=3,
        )
        t3 = time()
        print(
            f'Glitched GIF saved in "{full_path}"\nFrames = {args.frames}, Duration = {args.duration}, Loop = {args.loop}'
        )
    else:
        for i, frame in enumerate(glitch_img):
            frame_path = os.path.join(
                out_path, (f"{out_filename}_{i}.{out_fileex}"))
            frame.save(frame_path, compress_level=3)
        t3 = time()
        print(f'Glitched frames saved in "{out_filename}_*.png"')
    print(f"Time taken to glitch: {t1 - t0}")
    print(f"Time taken to save: {t3 - t2}")
    print(f"Total Time taken: {t3 - t0}")

    # Let the user know if new version is available
    if not is_latest(current_version):
        print('A new version of "glitch-this" is available. Please consider upgrading via `pip3 install --upgrade glitch-this`')


if __name__ == '__main__':
    main()
