import os
from rest_framework import serializers
from .models import Artist, Album, Song


class ArtistSerializer(serializers.ModelSerializer):
    album_count = serializers.SerializerMethodField()

    class Meta:
        model = Artist
        fields = [
            'id', 'name', 'bio', 'album_count',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_album_count(self, obj):
        return obj.albums.count()


class AlbumSerializer(serializers.ModelSerializer):
    artist_name = serializers.CharField(source='artist.name', read_only=True)
    song_count = serializers.SerializerMethodField()

    class Meta:
        model = Album
        fields = [
            'id', 'title', 'artist', 'artist_name',
            'cover', 'year', 'genre', 'song_count',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_song_count(self, obj):
        return obj.songs.count()


class SongListSerializer(serializers.ModelSerializer):
    artist_name = serializers.CharField(
        source='artist.name', read_only=True, allow_null=True
    )
    album_title = serializers.CharField(
        source='album.title', read_only=True, allow_null=True
    )
    duration_formatted = serializers.SerializerMethodField()
    audio_url = serializers.SerializerMethodField()

    class Meta:
        model = Song
        fields = [
            'id', 'title', 'artist_name', 'album_title',
            'track_number', 'duration', 'duration_formatted',
            'file_size', 'bit_rate', 'audio_url',
            'metadata_extracted', 'created_at',
        ]
        read_only_fields = fields

    def get_duration_formatted(self, obj):
        if obj.duration is None:
            return None
        minutes = int(obj.duration // 60)
        seconds = int(obj.duration % 60)
        return f'{minutes}:{seconds:02d}'

    def get_audio_url(self, obj):
        request = self.context.get('request')
        if obj.audio_file and request:
            return request.build_absolute_uri(obj.audio_file.url)
        return None


class SongDetailSerializer(SongListSerializer):
    artist = ArtistSerializer(read_only=True)
    album = AlbumSerializer(read_only=True)

    class Meta(SongListSerializer.Meta):
        fields = SongListSerializer.Meta.fields + [
            'artist', 'album', 'mime_type', 'updated_at',
        ]


class SongUploadSerializer(serializers.Serializer):
    file = serializers.FileField(
        allow_empty_file=False,
        help_text='Audio file to upload',
    )

    def validate_file(self, value):
        ext = os.path.splitext(value.name)[1].lower()
        if ext not in ('.mp3', '.flac', '.wav', '.ogg', '.m4a'):
            raise serializers.ValidationError(
                'Only .mp3, .flac, .wav, .ogg, .m4a files are supported.'
            )
        if value.size > 50 * 1024 * 1024:
            raise serializers.ValidationError(
                'File size must not exceed 50 MB.'
            )
        return value
