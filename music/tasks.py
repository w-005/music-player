import io
import os
import logging
from uuid import uuid4

from celery import shared_task
from django.core.files.base import ContentFile
from django.utils.text import slugify

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=5)
def extract_metadata_task(self, song_id):
    from .models import Song, Artist, Album

    try:
        song = Song.objects.select_for_update().get(pk=song_id)
    except Song.DoesNotExist:
        logger.error(f'Song {song_id} not found for metadata extraction.')
        return

    if song.metadata_extracted:
        logger.info(f'Song {song_id} already extracted, skipping.')
        return

    try:
        import mutagen

        file_path = song.audio_file.path
        audio = mutagen.File(file_path, easy=False)

        if audio is None:
            logger.warning(
                f'mutagen could not parse {file_path}; '
                f'marking extracted anyway.'
            )
            song.metadata_extracted = True
            song.save(update_fields=['metadata_extracted'])
            return

        tags = audio.tags if hasattr(audio, 'tags') else {}

        title = _get_tag(tags, 'TIT2') or song.title
        artist_name = _get_tag(tags, 'TPE1') or 'Unknown Artist'
        album_title = _get_tag(tags, 'TALB') or None
        track_number = _get_tag(tags, 'TRCK', numeric=True)
        genre = _get_tag(tags, 'TCON') or ''
        year = _get_tag(tags, 'TDRC', numeric=True) or _get_tag(tags, 'TYER', numeric=True)
        duration = int(audio.info.length) if hasattr(audio, 'info') else None
        bit_rate = int(audio.info.bitrate) if hasattr(audio, 'info') else None

        artist, _ = Artist.objects.get_or_create(name=artist_name.strip())

        album = None
        if album_title:
            album, _ = Album.objects.get_or_create(
                title=album_title.strip(),
                artist=artist,
                defaults={'genre': genre, 'year': year},
            )

        cover_data = _extract_cover(audio)
        if cover_data and album:
            filename = f'{slugify(album_title)}_{uuid4().hex[:8]}.jpg'
            album.cover.save(filename, ContentFile(cover_data), save=False)
            album.save(update_fields=['cover'])

        song.title = title.strip()
        song.artist = artist
        song.album = album
        song.track_number = track_number
        song.duration = duration
        song.bit_rate = bit_rate
        song.metadata_extracted = True
        song.save(update_fields=[
            'title', 'artist', 'album', 'track_number',
            'duration', 'bit_rate', 'metadata_extracted',
        ])

        logger.info(f'Metadata extracted for Song {song_id}: {song.title} by {artist.name}')

    except Exception as exc:
        logger.exception(f'Metadata extraction failed for Song {song_id}')
        raise self.retry(exc=exc)


def _get_tag(tags, *keys, numeric=False):
    import mutagen.id3
    for key in keys:
        frame = tags.get(key)
        if not frame:
            continue
        if isinstance(frame, mutagen.id3.Frame):
            val = str(frame)
        elif hasattr(frame, 'text'):
            text_list = frame.text
            val = str(text_list[0]) if text_list else None
        else:
            val = str(frame)
        if val:
            if numeric:
                val = val.split('/')[0].strip()
                try:
                    return int(val)
                except (ValueError, TypeError):
                    return None
            return val
    return None


def _extract_cover(audio):
    if hasattr(audio, 'tags') and audio.tags:
        for tag_key in audio.tags.keys():
            if tag_key.startswith('APIC'):
                apic = audio.tags[tag_key]
                if hasattr(apic, 'data'):
                    return apic.data
    return None
