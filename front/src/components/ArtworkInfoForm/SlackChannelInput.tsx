import React, { useEffect, Suspense } from "react";
import { Button, Form } from "react-bootstrap";
import {
  Controller,
  useFieldArray,
  useFormContext,
  useWatch,
} from "react-hook-form";
import { graphql } from "react-relay";
import { PreloadedQuery, usePreloadedQuery, useQueryLoader } from "react-relay";

import { UploadArtworkValues } from "../../forms/uploadArtwork";
import { SlackChannelInputQuery } from "./__generated__/SlackChannelInputQuery.graphql";

// 一度に共有できるSlackチャンネル数の上限
// api/src/goduploader/graphql/type/mutation/upload_artwork.py の値と揃えること
const MAX_SLACK_CHANNELS = 10;

const slackChannelInputQuery = graphql`
  query SlackChannelInputQuery {
    allSlackChannels {
      id
      name
    }
  }
`;

export const SlackChannelInput: React.FC = () => {
  const { control } = useFormContext<UploadArtworkValues>();
  const notifySlack = useWatch({ control, name: "notifySlack" });
  const [queryRef, loadQuery] = useQueryLoader<SlackChannelInputQuery>(
    slackChannelInputQuery,
  );

  useEffect(() => {
    loadQuery({}, { fetchPolicy: "store-and-network" });
  }, [loadQuery]);

  return (
    <>
      <Form.Label>投稿先のチャンネル(迷惑厳禁！)</Form.Label>
      <Suspense fallback={null}>
        {notifySlack && queryRef && <ChannelRows queryRef={queryRef} />}
        {!notifySlack && <ChannelRowsDisabled />}
      </Suspense>
    </>
  );
};

const ChannelRowsDisabled: React.FC = () => (
  <div className="row g-2 mb-2">
    <div className="col-lg">
      <Form.Select disabled>
        <option />
      </Form.Select>
    </div>
  </div>
);

const ChannelRows: React.FC<{
  queryRef: PreloadedQuery<SlackChannelInputQuery>;
}> = ({ queryRef }) => {
  const { control } = useFormContext<UploadArtworkValues>();
  const { fields, append, remove } = useFieldArray({
    control,
    name: "slackChannels",
  });
  const selectedIds = useWatch({ control, name: "slackChannels" }).map(
    ({ channelId }) => channelId,
  );
  const { allSlackChannels } = usePreloadedQuery<SlackChannelInputQuery>(
    slackChannelInputQuery,
    queryRef,
  );

  const sortedChannels = allSlackChannels
    .slice()
    .sort((a, b) => a?.name.localeCompare(b?.name || "") || 0);

  // 空文字（未選択）は除外して、実際に選択済みのチャンネル数を数える
  const realSelectedSet = new Set(selectedIds.filter((id) => id !== ""));
  const canAddMore =
    fields.length < MAX_SLACK_CHANNELS &&
    sortedChannels.some((ch) => ch && !realSelectedSet.has(ch.id));

  return (
    <>
      {fields.map((field, index) => {
        const otherSelected = new Set(
          selectedIds.filter((id, i) => i !== index && id !== ""),
        );
        return (
          <div key={field.id} className="row g-2 mb-2">
            <div className="col-lg">
              {/* 選択肢が増減しても選択中の値を保てるように、register ではなく Controller で制御する */}
              <Controller
                control={control}
                name={`slackChannels.${index}.channelId`}
                render={({ field: selectField }) => (
                  <Form.Select
                    id={index === 0 ? "channel_id" : undefined}
                    {...selectField}
                  >
                    <option value="">チャンネルを選択してください</option>
                    {sortedChannels.map((channel, i) => {
                      if (!channel) return null;
                      if (otherSelected.has(channel.id)) return null;
                      return (
                        <option key={i} value={channel.id}>
                          {channel.name}
                        </option>
                      );
                    })}
                  </Form.Select>
                )}
              />
            </div>
            {fields.length > 1 && (
              <div className="col-auto">
                <Button
                  variant="outline-secondary"
                  onClick={() => remove(index)}
                  aria-label="チャンネルを削除"
                >
                  &times;
                </Button>
              </div>
            )}
          </div>
        );
      })}
      <Button
        variant="outline-primary"
        size="sm"
        disabled={!canAddMore}
        onClick={() => append({ channelId: "" }, { shouldFocus: false })}
      >
        チャンネルを追加
      </Button>
    </>
  );
};
