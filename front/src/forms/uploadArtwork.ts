import { useForm } from "react-hook-form";
import { useRelayEnvironment } from "react-relay";
import { useNavigate } from "react-router";

import { useShowWarnings } from "../contexts/WarningContext";
import { commitUploadArtworkMutation } from "../mutation/UploadArtwork";
import {
  ageRestrictionToRating,
  ArtworkInformationValues,
} from "./artworkInformation";
import { setSubmitError, submitMutation } from "./submitMutation";

export type UploadArtworkValues = ArtworkInformationValues & {
  // useFieldArray はオブジェクトの配列しか扱えないので、値をオブジェクトで包む
  files: { file: Blob }[];
  slackChannels: { channelId: string }[];
  notifySlack: boolean;
  showThumbnail: boolean;
  notifyTwitter: boolean;
  twitterUserName: string;
};

const defaultValues: UploadArtworkValues = {
  title: "",
  caption: "",
  tags: [],
  ageRestriction: "UNSELECTED",
  files: [],
  slackChannels: [{ channelId: "C039TN7Q1" }], // #graphics
  notifySlack: false,
  showThumbnail: true,
  notifyTwitter: false,
  twitterUserName: "",
};

/** 作品の投稿フォーム。投稿に成功すると作品詳細ページに遷移し、共有などに失敗していれば警告を表示する */
export const useUploadArtworkForm = (
  initialValues: Partial<UploadArtworkValues>,
) => {
  const environment = useRelayEnvironment();
  const navigate = useNavigate();
  const showWarnings = useShowWarnings();
  const form = useForm<UploadArtworkValues>({
    defaultValues: { ...defaultValues, ...initialValues },
  });

  const onSubmit = form.handleSubmit(async (values) => {
    const rating = ageRestrictionToRating(values.ageRestriction);
    if (rating === null) {
      return;
    }

    try {
      const { uploadArtwork } = await submitMutation(
        commitUploadArtworkMutation,
        environment,
        {
          variables: {
            connections: [],
            input: {
              title: values.title,
              caption: values.caption,
              tags: values.tags,
              files: values.files.map(() => null),
              shareOption: values.notifySlack
                ? values.showThumbnail
                  ? "SHARE_TO_SLACK_WITH_IMAGE"
                  : "SHARE_TO_SLACK"
                : "NONE",
              twitterShareOption: {
                // チェックした後に年齢制限を変えた場合も共有しない
                share: values.notifyTwitter && values.ageRestriction === "SAFE",
                username: values.twitterUserName,
              },
              rating,
              channelIds: values.slackChannels
                .map(({ channelId }) => channelId)
                .filter((id) => id !== ""),
            },
          },
          uploadables: Object.fromEntries(
            values.files.map(({ file }, i) => [
              `variables.input.files.${i}`,
              file,
            ]),
          ),
        },
      );

      if (uploadArtwork?.artwork) {
        navigate(`/artwork/${uploadArtwork.artwork.id}`, { replace: true });
        if (uploadArtwork.warnings.length > 0) {
          showWarnings(
            "作品を投稿しましたが、一部の処理に失敗しました",
            uploadArtwork.warnings,
          );
        }
      }
    } catch (error) {
      setSubmitError(form.setError, error);
    }
  });

  return { form, onSubmit };
};
