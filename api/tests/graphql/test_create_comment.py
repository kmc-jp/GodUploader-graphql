from goduploader.db import session
from goduploader.model import Comment
from strawberry.relay import to_base64
from tests.util import create_account, create_artwork, mock_context

CREATE_COMMENT_QUERY = """
mutation CreateCommentTestMutation($artworkId: ID!, $text: String!) {
    createComment(input: {artworkId: $artworkId, text: $text}) {
        comment {
            id
        }
    }
}
"""


def test_create_comment(client):
    account = create_account()
    artwork = create_artwork()

    result = client.execute(
        CREATE_COMMENT_QUERY,
        variables={
            "artworkId": to_base64("Artwork", artwork.id),
            "text": "こんにちは",
        },
        context=mock_context(kmcid=account.kmcid),
    )
    assert "errors" not in result

    comment = session.query(Comment).filter_by(artwork_id=artwork.id).first()
    assert comment is not None
    assert comment.text == "こんにちは"


def test_create_comment_strip(client):
    account = create_account()
    artwork = create_artwork()

    result = client.execute(
        CREATE_COMMENT_QUERY,
        variables={
            "artworkId": to_base64("Artwork", artwork.id),
            "text": "      \nこんにちは  \r\n",
        },
        context=mock_context(kmcid=account.kmcid),
    )
    assert "errors" not in result

    comment = session.query(Comment).filter_by(artwork_id=artwork.id).first()
    assert comment is not None
    assert comment.text == "こんにちは"
