import os
import logging

from django.http import Http404
from django.shortcuts import get_object_or_404

from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response

from .models import Song, Album, Artist
from .serializers import (
    ArtistSerializer,
    AlbumSerializer,
    SongListSerializer,
    SongDetailSerializer,
    SongUploadSerializer,
)
from .tasks import extract_metadata_task
from .streaming import serve_file_with_range

logger = logging.getLogger(__name__)


class ArtistViewSet(viewsets.ModelViewSet):
    queryset = Artist.objects.all()
    serializer_class = ArtistSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    search_fields = ['name']
    ordering_fields = ['name', 'created_at']


class AlbumViewSet(viewsets.ModelViewSet):
    queryset = Album.objects.select_related('artist').all()
    serializer_class = AlbumSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    search_fields = ['title', 'artist__name']
    ordering_fields = ['title', 'year', 'created_at']

    def get_queryset(self):
        qs = super().get_queryset()
        artist_id = self.request.query_params.get('artist')
        if artist_id:
            qs = qs.filter(artist_id=artist_id)
        return qs


class SongViewSet(viewsets.ModelViewSet):
    queryset = Song.objects.select_related('artist', 'album').all()
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    search_fields = ['title', 'artist__name', 'album__title']
    ordering_fields = ['title', 'duration', 'created_at', 'file_size']

    def get_serializer_class(self):
        if self.action == 'list':
            return SongListSerializer
        return SongDetailSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        artist_id = self.request.query_params.get('artist')
        album_id = self.request.query_params.get('album')
        if artist_id:
            qs = qs.filter(artist_id=artist_id)
        if album_id:
            qs = qs.filter(album_id=album_id)
        return qs

    def perform_create(self, serializer):
        serializer.save(uploaded_by=self.request.user)

    @action(
        detail=False,
        methods=['post'],
        parser_classes=[MultiPartParser, FormParser],
        permission_classes=[permissions.IsAuthenticated],
        url_path='upload',
    )
    def upload(self, request):
        ser = SongUploadSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        uploaded_file = ser.validated_data['file']

        song = Song.objects.create(
            title=os.path.splitext(uploaded_file.name)[0],
            audio_file=uploaded_file,
            file_size=uploaded_file.size,
            uploaded_by=request.user,
        )

        extract_metadata_task.delay(song.id)

        out_ser = SongDetailSerializer(song, context={'request': request})
        return Response(out_ser.data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def stream_song(request, song_id):
    song = get_object_or_404(Song, pk=song_id)
    if not song.audio_file:
        raise Http404('No audio file associated with this song')

    return serve_file_with_range(
        request,
        song.audio_file.name,
        content_type=song.mime_type or 'audio/mpeg',
    )
