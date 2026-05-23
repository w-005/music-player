from django.contrib import admin
from .models import Artist, Album, Song


@admin.register(Artist)
class ArtistAdmin(admin.ModelAdmin):
    list_display = ['name', 'created_at']
    search_fields = ['name']


@admin.register(Album)
class AlbumAdmin(admin.ModelAdmin):
    list_display = ['title', 'artist', 'year', 'genre']
    list_filter = ['year', 'genre']
    search_fields = ['title', 'artist__name']


@admin.register(Song)
class SongAdmin(admin.ModelAdmin):
    list_display = [
        'title', 'artist', 'album', 'duration',
        'file_size', 'metadata_extracted', 'uploaded_by',
    ]
    list_filter = ['metadata_extracted', 'mime_type', 'created_at']
    search_fields = ['title', 'artist__name', 'album__title']
    date_hierarchy = 'created_at'
