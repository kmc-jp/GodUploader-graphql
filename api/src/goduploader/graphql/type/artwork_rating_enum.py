import strawberry
from goduploader.model.artwork import ArtworkRatingEnum as ArtworkRatingEnumType

ArtworkRatingEnum = strawberry.enum(
    ArtworkRatingEnumType,
    name="ArtworkRatingEnum",
    description="作品の年齢制限 (全年齢/R-18/R-18G) を表すenum",
)
