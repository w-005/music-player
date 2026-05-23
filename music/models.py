import os
from django.db import models
from django.core.validators import MinValueValidator
from django.utils.text import slugify


def song_upload_to(instance, filename):
    return os.path.join('songs', instance.uploaded_by.username, filename)


def cover_upload_to(instance, filename):
    ext = filename.rsplit('.', 1)[-1] if '.' in filename else 'jpg'
    return os.path.join('covers', f'{slugify(instance.title)}.{ext}')


class Artist(models.Model):
    name = models.CharField(max_length=500, unique=True, db_index=True)
    bio = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Album(models.Model):
    title = models.CharField(max_length=500, db_index=True)
    artist = models.ForeignKey(
        Artist, on_delete=models.CASCADE, related_name='albums'
    )
    cover = models.ImageField(upload_to=cover_upload_to, blank=True, null=True)
    year = models.PositiveSmallIntegerField(blank=True, null=True)
    genre = models.CharField(max_length=200, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['title']
        unique_together = [('title', 'artist')]

    def __str__(self):
        return f'{self.title} — {self.artist.name}'


class Song(models.Model):
    title = models.CharField(max_length=500, db_index=True)
    artist = models.ForeignKey(
        Artist, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='songs'
    )
    album = models.ForeignKey(
        Album, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='songs'
    )
    track_number = models.PositiveSmallIntegerField(blank=True, null=True)
    duration = models.FloatField(
        blank=True, null=True,
        validators=[MinValueValidator(0.0)],
        help_text='Duration in seconds'
    )
    audio_file = models.FileField(upload_to=song_upload_to)
    file_size = models.BigIntegerField(
        blank=True, null=True,
        help_text='File size in bytes'
    )
    bit_rate = models.PositiveIntegerField(
        blank=True, null=True,
        help_text='Bit rate in bps'
    )
    mime_type = models.CharField(
        max_length=100, blank=True, default='audio/mpeg'
    )
    uploaded_by = models.ForeignKey(
        'auth.User', on_delete=models.CASCADE, related_name='uploads'
    )
    metadata_extracted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['title', 'artist']),
        ]

    def __str__(self):
        return self.title or os.path.basename(self.audio_file.name)

    def save(self, *args, **kwargs):
        if not self.pk and self.audio_file:
            ext = os.path.splitext(self.audio_file.name)[1].lower()
            self.mime_type = {
                '.mp3': 'audio/mpeg',
                '.flac': 'audio/flac',
                '.wav': 'audio/wav',
                '.ogg': 'audio/ogg',
                '.m4a': 'audio/mp4',
                '.wma': 'audio/x-ms-wma',
            }.get(ext, 'audio/mpeg')
        super().save(*args, **kwargs)
