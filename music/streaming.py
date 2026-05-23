import os
import re
import datetime

from django.http import FileResponse, HttpResponse, Http404
from django.conf import settings


def serve_file_with_range(request, file_path, content_type='audio/mpeg'):
    """
    Development-only view that supports HTTP Range requests (206 Partial Content).
    For production, replace with Nginx X-Accel-Redirect or cloud signed URLs.
    """
    full_path = os.path.join(settings.MEDIA_ROOT, file_path)
    if not os.path.exists(full_path):
        raise Http404('File not found')

    file_size = os.path.getsize(full_path)

    range_header = request.META.get('HTTP_RANGE', '').strip()
    if range_header:
        return _range_response(full_path, file_size, range_header, content_type)

    response = FileResponse(open(full_path, 'rb'), content_type=content_type)
    response['Accept-Ranges'] = 'bytes'
    response['Content-Length'] = file_size
    return response


def _range_response(full_path, file_size, range_header, content_type):
    match = re.match(r'bytes=(\d+)-(\d*)', range_header)
    if not match:
        response = FileResponse(open(full_path, 'rb'), content_type=content_type)
        response['Content-Length'] = file_size
        response['Accept-Ranges'] = 'bytes'
        return response

    start = int(match.group(1))
    end_str = match.group(2)
    end = int(end_str) if end_str else file_size - 1

    if start >= file_size:
        response = HttpResponse(status=416)
        response['Content-Range'] = f'bytes */{file_size}'
        return response

    end = min(end, file_size - 1)
    content_length = end - start + 1

    with open(full_path, 'rb') as f:
        f.seek(start)
        data = f.read(content_length)

    response = HttpResponse(data, status=206, content_type=content_type)
    response['Content-Range'] = f'bytes {start}-{end}/{file_size}'
    response['Content-Length'] = content_length
    response['Accept-Ranges'] = 'bytes'
    response['Last-Modified'] = _http_date(os.path.getmtime(full_path))
    return response


def _http_date(timestamp):
    dt = datetime.datetime.fromtimestamp(timestamp, tz=datetime.timezone.utc)
    return dt.strftime('%a, %d %b %Y %H:%M:%S GMT')
