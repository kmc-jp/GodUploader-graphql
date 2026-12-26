from goduploader.model import Artwork
from strawberry.relay import to_base64


def test_artwork_url():
    artwork = Artwork(id=1)
    assert artwork.artwork_url == f"http://localhost:3000/test/artwork/{to_base64('Artwork', 1)}"
