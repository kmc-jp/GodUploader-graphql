from typing import Optional

import strawberry
from goduploader.db import commit
from goduploader.graphql.type.account import Account
from goduploader.text_limit import MAX_NAME_LENGTH, validate_length


@strawberry.input
class UpdateAccountInput:
    name: str = strawberry.field(description="更新後の表示名")
    client_mutation_id: Optional[str] = None


@strawberry.type
class UpdateAccountPayload:
    account: Optional[Account]
    client_mutation_id: Optional[str]


async def update_account(
    info: strawberry.Info, input: UpdateAccountInput
) -> Optional[UpdateAccountPayload]:
    current_user = info.context.user
    if current_user is None:
        raise Exception("Please login")

    validate_length("表示名", input.name, MAX_NAME_LENGTH)

    async with info.context.transaction() as session:
        current_user.name = input.name

        await commit(session)

    return UpdateAccountPayload(
        account=current_user, client_mutation_id=input.client_mutation_id
    )
