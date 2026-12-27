import React, { useCallback } from "react";
import { Card, Spinner } from "react-bootstrap";
import { graphql } from "react-relay";
import { useLazyLoadQuery, usePaginationFragment } from "react-relay";
import { Navigate, useParams } from "react-router";

import { ArtworkListItem } from "../components/ArtworkListItem";
import { InfiniteScroll } from "../components/InfiniteScroll";
import { UpdateTagModal } from "../components/TaggedArtworks/UpdateTagModal";
import { TaggedArtworkListPaginationQuery } from "./__generated__/TaggedArtworkListPaginationQuery.graphql";
import { TaggedArtworksQuery } from "./__generated__/TaggedArtworksQuery.graphql";
import { TaggedArtworks_artworks$key } from "./__generated__/TaggedArtworks_artworks.graphql";

export const TaggedArtworks: React.FC = () => {
  const { tag = "" } = useParams<{ tag: string }>();
  // NOTE: # などの文字列がパーセントエンコードされているのでデコードしておく
  const decodedTag = decodeURIComponent(tag);

  if (decodedTag === "R-18") {
    return <Navigate to="/artworks?mode=r_18" replace />;
  }

  if (decodedTag === "R-18G") {
    return <Navigate to="/artworks?mode=r_18g" replace />;
  }

  return <Inner tag={decodedTag} />;
};

const Inner: React.FC<{ tag: string }> = ({ tag }) => {
  const data = useLazyLoadQuery<TaggedArtworksQuery>(
    graphql`
      query TaggedArtworksQuery($tag: String!) {
        tagByName(name: $tag) {
          ...UpdateTagModal_tag
          editFreezed
        }
        ...TaggedArtworks_artworks
      }
    `,
    { tag },
    { fetchPolicy: "store-and-network" },
  );

  const { tagByName } = data;
  if (!tagByName) {
    return <div>タグはありません</div>;
  }

  return (
    <div>
      <Card>
        <Card.Header>
          <h2 className="text-center">タグ&quot;{tag}&quot;の絵たち</h2>
          {!tagByName.editFreezed && (
            <div className="d-flex justify-content-center mb-2">
              <UpdateTagModal tagKey={tagByName} />
            </div>
          )}
        </Card.Header>
        <Card.Body>
          <ArtworkList artworks={data} />
        </Card.Body>
      </Card>
    </div>
  );
};

const ArtworkList: React.FC<{
  artworks: TaggedArtworks_artworks$key;
}> = ({ artworks: queryRef }) => {
  const {
    data: { taggedArtworks },
    loadNext,
    hasNext,
    isLoadingNext,
  } = usePaginationFragment<
    TaggedArtworkListPaginationQuery,
    TaggedArtworks_artworks$key
  >(
    // 作成日時が同じ作品があっても順序が変わらず、続きを重複や抜けなく読み込めるように、IDでも並び替える
    graphql`
      fragment TaggedArtworks_artworks on Query
      @argumentDefinitions(
        cursor: { type: "String" }
        count: { type: "Int", defaultValue: 40 }
      )
      @refetchable(queryName: "TaggedArtworkListPaginationQuery") {
        taggedArtworks(
          tag: $tag
          first: $count
          after: $cursor
          sort: [CREATED_AT_DESC, ID_DESC]
        ) @connection(key: "TaggedArtworks_taggedArtworks") {
          edges {
            node {
              ...ArtworkListItem_artwork
            }
          }
        }
      }
    `,
    queryRef,
  );

  const handleLoadArtworks = useCallback(() => {
    if (!hasNext || isLoadingNext) {
      return;
    }

    loadNext(20);
  }, [hasNext, isLoadingNext, loadNext]);

  return (
    <InfiniteScroll
      loadMore={handleLoadArtworks}
      hasMore={hasNext && !isLoadingNext}
      loader={
        <div key={0} className="d-flex justify-content-center">
          <Spinner animation="border" variant="light" role="status">
            <span className="visually-hidden">Loading...</span>
          </Spinner>
        </div>
      }
    >
      <div className="row row-cols-1 row-cols-lg-4">
        {taggedArtworks?.edges.map((edge, i) => {
          if (!(edge && edge.node)) {
            return null;
          }

          return (
            <div key={i} className="col p-2">
              <ArtworkListItem artwork={edge.node} />
            </div>
          );
        })}
      </div>
    </InfiniteScroll>
  );
};
