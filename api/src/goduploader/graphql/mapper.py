from strawberry_sqlalchemy_mapper import StrawberrySQLAlchemyMapper

# モデルのカラムをGraphQLのフィールドに変換する
#
# リレーションのフィールドは自動生成させず、各typeで明示的に定義すること。
# mapperが生成するリゾルバには以下の問題がある (0.9.0で確認)
# - 多対多のリレーション (Artwork.tags など) を解決できない
# - first や last による件数の制限が、親ごとではなく全ての親の合計に対してかかる
mapper = StrawberrySQLAlchemyMapper()
