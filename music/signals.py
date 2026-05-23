from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Song
from .tasks import extract_metadata_task


@receiver(post_save, sender=Song)
def on_song_created(sender, instance, created, **kwargs):
    if created and not instance.metadata_extracted:
        extract_metadata_task.delay(instance.id)
