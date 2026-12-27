import React, { useState } from "react";
import { Alert, Button } from "react-bootstrap";
import { FormProvider, useController, useForm } from "react-hook-form";
import { graphql } from "react-relay";
import { useFragment, useRelayEnvironment } from "react-relay";

import { AgeRestrictionInput } from "../../components/ArtworkInfoForm/AgeRestrictionInput";
import { CaptionInput } from "../../components/ArtworkInfoForm/CaptionInput";
import { FilesizeBar } from "../../components/ArtworkInfoForm/FilesizeBar";
import { TagsInput } from "../../components/ArtworkInfoForm/TagsInput";
import { TitleInput } from "../../components/ArtworkInfoForm/TitleInput";
import { FormErrors } from "../../components/FormErrors";
import { ModalForm } from "../../components/ModalForm";
import {
  ageRestrictionToRating,
  ArtworkInformationValues,
  ratingToAgeRestriction,
} from "../../forms/artworkInformation";
import {
  MAX_FILESIZE,
  MAX_FILESIZE_MB,
  sumFilesize,
} from "../../forms/filesize";
import { setSubmitError, submitMutation } from "../../forms/submitMutation";
import { commitUpdateArtworkMutation } from "../../mutation/UpdateArtwork";
import { IllustReplacementInput } from "./IllustReplacementInput";
import {
  UpdateArtworkForm_artwork$data,
  UpdateArtworkForm_artwork$key,
} from "./__generated__/UpdateArtworkForm_artwork.graphql";

interface Props {
  artworkKey: UpdateArtworkForm_artwork$key;
}

type UpdateArtworkValues = ArtworkInformationValues & {
  /** 画像のID → 差し替え後の画像 */
  replacements: Record<string, File>;
};

const toFormValues = (
  artwork: UpdateArtworkForm_artwork$data,
): UpdateArtworkValues => ({
  title: artwork.title,
  caption: artwork.caption,
  tags: (artwork.tags?.edges || []).flatMap((edge) =>
    edge?.node?.name ? [edge.node.name] : [],
  ),
  ageRestriction: ratingToAgeRestriction(artwork.rating),
  replacements: {},
});

export const UpdateArtworkModal: React.FC<Props> = ({ artworkKey }) => {
  const artwork = useFragment<UpdateArtworkForm_artwork$key>(
    graphql`
      fragment UpdateArtworkForm_artwork on Artwork {
        id
        title
        caption
        rating
        illusts {
          edges {
            node {
              id
              thumbnailUrl
            }
          }
        }
        tags {
          edges {
            node {
              name
            }
          }
        }
      }
    `,
    artworkKey,
  );
  const environment = useRelayEnvironment();
  const illusts = (artwork.illusts?.edges || []).flatMap((edge) =>
    edge?.node ? [edge.node] : [],
  );

  const [show, setShow] = useState(false);
  const form = useForm<UpdateArtworkValues>({
    defaultValues: toFormValues(artwork),
  });
  const {
    control,
    handleSubmit,
    reset,
    setError,
    formState: { errors, isSubmitting },
  } = form;
  const {
    field: { value: replacements, onChange: setReplacements },
  } = useController({ control, name: "replacements" });
  const totalFilesize = sumFilesize(Object.values(replacements));
  const filesizeLimitExceeded = totalFilesize >= MAX_FILESIZE;

  const handleReplacementChange = (
    illustId: string,
    file: File | undefined,
  ) => {
    const next = { ...replacements };
    if (file) {
      next[illustId] = file;
    } else {
      delete next[illustId];
    }
    setReplacements(next);
  };

  const handleShow = () => {
    // 前回の編集内容を破棄して、最新の作品情報から編集を始める
    reset(toFormValues(artwork));
    setShow(true);
  };

  const handleHide = () => {
    if (isSubmitting) {
      return;
    }
    setShow(false);
  };

  const onSubmit = handleSubmit(async (values) => {
    const replacementEntries = Object.entries(values.replacements);

    try {
      await submitMutation(commitUpdateArtworkMutation, environment, {
        variables: {
          input: {
            id: artwork.id,
            title: values.title,
            caption: values.caption,
            tags: values.tags,
            rating: ageRestrictionToRating(values.ageRestriction),
            illustReplacements: replacementEntries.map(([illustId]) => ({
              illustId,
              file: null,
            })),
          },
        },
        uploadables:
          replacementEntries.length > 0
            ? Object.fromEntries(
                replacementEntries.map(([, file], i) => [
                  `variables.input.illustReplacements.${i}.file`,
                  file,
                ]),
              )
            : undefined,
      });
      setShow(false);
    } catch (error) {
      setSubmitError(setError, error);
    }
  });

  return (
    <>
      <Button variant="primary" onClick={handleShow}>
        情報の編集
      </Button>
      <FormProvider {...form}>
        <ModalForm
          show={show}
          onHide={handleHide}
          onSubmit={onSubmit}
          title="神絵の情報編集"
          size="xl"
          submittingLabel="保存中……"
          isSubmitting={isSubmitting}
          submitDisabled={filesizeLimitExceeded}
        >
          {illusts.length > 0 && (
            <div className="mb-3">
              <p>
                差し替える画像を選択{" "}
                <span className="text-danger">
                  (GIF/JPEG/PNG形式, 合計{MAX_FILESIZE_MB}MBまで)
                </span>
              </p>
              {totalFilesize > 0 && (
                <FilesizeBar
                  filesize={totalFilesize}
                  maxFilesize={MAX_FILESIZE}
                />
              )}
              {filesizeLimitExceeded && (
                <Alert variant="danger" className="mt-3">
                  アップロードするファイルのサイズが大きすぎます
                </Alert>
              )}
              <div className="d-flex flex-wrap gap-2 mt-2">
                {illusts.map((illust, i) => (
                  <IllustReplacementInput
                    key={illust.id}
                    number={i + 1}
                    thumbnailUrl={illust.thumbnailUrl}
                    file={replacements[illust.id]}
                    disabled={isSubmitting}
                    onChange={(file) =>
                      handleReplacementChange(illust.id, file)
                    }
                  />
                ))}
              </div>
            </div>
          )}
          <div className="mb-3">
            <TitleInput />
          </div>
          <div className="mb-3">
            <CaptionInput />
          </div>
          <div className="mb-3">
            <TagsInput />
          </div>
          <div className="mb-3">
            <AgeRestrictionInput />
          </div>
          <FormErrors errors={errors} className="mt-3" />
        </ModalForm>
      </FormProvider>
    </>
  );
};
