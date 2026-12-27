import React from "react";
import { useFormContext, useWatch } from "react-hook-form";

import { UploadArtworkValues } from "../../forms/uploadArtwork";
import { SlackChannelInput } from "./SlackChannelInput";

/** 作品を投稿するときの、SlackやTwitterへの共有設定 */
export const ShareInput: React.FC = () => {
  const { control, register, setValue } = useFormContext<UploadArtworkValues>();
  const [ageRestriction, notifySlack, notifyTwitter] = useWatch({
    control,
    name: ["ageRestriction", "notifySlack", "notifyTwitter"],
  });
  const canShareToTwitter = ageRestriction === "SAFE";

  return (
    <>
      <div className="mb-3">
        <label htmlFor="notify_slack">Slackに通知する</label>
        <input type="checkbox" id="notify_slack" {...register("notifySlack")} />
      </div>
      <div className="mb-3">
        <label htmlFor="notify_twitter">
          Twitterにも投稿する (KMCのアカウントで公開されるので注意)
        </label>
        {/* 年齢制限によって、入力値とは別に表示上のチェックを外すので register は使わない */}
        <input
          type="checkbox"
          id="notify_twitter"
          checked={canShareToTwitter && notifyTwitter}
          disabled={!canShareToTwitter}
          onChange={(e) => setValue("notifyTwitter", e.target.checked)}
        />
      </div>
      {canShareToTwitter ? (
        notifyTwitter && (
          <div className="mb-3">
            Twitter投稿時のユーザー名
            <input
              type="text"
              id="twitter_name"
              {...register("twitterUserName")}
            />
          </div>
        )
      ) : (
        <p className="mb-3 text-danger">
          年齢制限のある作品をTwitterに共有することはできません
        </p>
      )}
      <div className="mb-3">
        <label htmlFor="show_thumbnail">
          サムネイルを表示する (Gyazoに自動的に投稿されます)
        </label>
        {/* disabled を register に渡すと値が undefined になるので、属性として渡す */}
        <input
          type="checkbox"
          id="show_thumbnail"
          {...register("showThumbnail")}
          disabled={!notifySlack}
        />
      </div>
      <div className="mb-3">
        <SlackChannelInput />
      </div>
    </>
  );
};
