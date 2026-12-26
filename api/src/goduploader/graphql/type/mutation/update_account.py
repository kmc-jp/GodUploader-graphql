from typing import Optional

import strawberry
from goduploader.db import session
from goduploader.graphql.type.account import Account


@strawberry.input
class UpdateAccountInput:
    name: str = strawberry.field(description="更新後の表示名")
    client_mutation_id: Optional[str] = None


@strawberry.type
class UpdateAccountPayload:
    account: Optional[Account]
    client_mutation_id: Optional[str]


def update_account(
    info: strawberry.Info, input: UpdateAccountInput
) -> Optional[UpdateAccountPayload]:
    current_user = info.context.user
    if current_user is None:
        raise Exception("Please login")

    current_user.name = input.name

    session.commit()

    return UpdateAccountPayload(
        account=current_user, client_mutation_id=input.client_mutation_id
    )
