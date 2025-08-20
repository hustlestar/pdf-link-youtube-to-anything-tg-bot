"""YouTube video processing module for downloading and extracting content."""

import logging
import re
import tempfile
from pathlib import Path
from typing import Optional

import yt_dlp

logger = logging.getLogger(__name__)

class YouTubeProcessor:
    """Handles YouTube video downloading and transcript extraction."""

    @staticmethod
    def is_youtube_url(text: str) -> bool:
        """Check if the text is a YouTube URL."""
        youtube_patterns = [
            r'(?:https?:\/\/)?(?:www\.)?(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/embed\/)',
            r'(?:https?:\/\/)?(?:www\.)?youtube\.com\/shorts\/',
            r'(?:https?:\/\/)?(?:m\.)?youtube\.com\/watch\?v='
        ]
        
        text = text.strip()
        return any(re.search(pattern, text, re.IGNORECASE) for pattern in youtube_patterns)

    @staticmethod
    async def extract_content_from_url(url: str) -> Optional[dict]:
        """Extract content from a YouTube URL."""
        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                temp_path = Path(temp_dir)
                
                # Configure yt-dlp options
                ydl_opts = {
                    'format': 'best[height<=720]',  # Limit quality to reduce download time
                    'outtmpl': str(temp_path / '%(title)s.%(ext)s'),
                    'writesubtitles': True,
                    'writeautomaticsub': True,
                    'subtitleslangs': ['en', 'en-US', 'en-GB'],
                    'ignoreerrors': True,
                    'no_warnings': True,
                    'extract_flat': False,
                }

                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    # First, extract info without downloading
                    info = ydl.extract_info(url, download=False)
                    
                    if not info:
                        logger.error("Could not extract video info")
                        return None

                    title = info.get('title', 'Unknown Title')
                    description = info.get('description', '')
                    duration = info.get('duration', 0)
                    
                    # Try to get transcript/subtitles
                    transcript = await YouTubeProcessor._extract_transcript(ydl, url, temp_path)
                    
                    return {
                        'title': title,
                        'description': description,
                        'duration': duration,
                        'transcript': transcript,
                        'url': url
                    }

        except Exception as e:
            logger.error(f"Error extracting content from YouTube URL {url}: {e}")
            return None

    @staticmethod
    async def _extract_transcript(ydl, url: str, temp_path: Path) -> Optional[str]:
        """Extract transcript/subtitles from YouTube video."""
        try:
            # Try to download with subtitles
            ydl_subtitle_opts = {
                'writesubtitles': True,
                'writeautomaticsub': True,
                'subtitleslangs': ['en', 'en-US', 'en-GB'],
                'skip_download': True,  # Only download subtitles
                'outtmpl': str(temp_path / '%(title)s.%(ext)s'),
                'ignoreerrors': True,
                'no_warnings': True,
            }
            
            with yt_dlp.YoutubeDL(ydl_subtitle_opts) as subtitle_ydl:
                subtitle_ydl.download([url])
            
            # Look for subtitle files
            subtitle_files = list(temp_path.glob('*.vtt')) + list(temp_path.glob('*.srt'))
            
            if subtitle_files:
                subtitle_file = subtitle_files[0]
                with open(subtitle_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Clean VTT/SRT format
                transcript = YouTubeProcessor._clean_subtitle_content(content)
                return transcript
            
            logger.warning("No subtitles found for the video")
            return None

        except Exception as e:
            logger.error(f"Error extracting transcript: {e}")
            return None

    @staticmethod
    def _clean_subtitle_content(content: str) -> str:
        """Clean subtitle content from VTT/SRT format."""
        lines = content.split('\n')
        text_lines = []
        
        for line in lines:
            line = line.strip()
            
            # Skip empty lines, timestamps, and VTT headers
            if (not line or 
                line.startswith('WEBVTT') or 
                '-->' in line or 
                line.isdigit() or
                re.match(r'^\d{2}:\d{2}:\d{2}', line)):
                continue
            
            line = re.sub(r'<[^>]+>', '', line)  # Remove HTML tags
            line = re.sub(r'\d{2}:\d{2}:\d{2},\d{3}', '', line)  # Remove timestamps
            
            if line and line not in text_lines:  # Avoid duplicates
                text_lines.append(line)
        
        return ' '.join(text_lines)