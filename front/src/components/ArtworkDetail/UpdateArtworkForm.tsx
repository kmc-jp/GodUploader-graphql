import React, { useCallback, useMemo, useState } from "react";
import { Alert, Button } from "react-bootstrap";
import { graphql } from "react-relay";
import { useFragment, useRelayEnvironment } from "react-relay";

import { AgeRestrictionInput } from "../../components/ArtworkInfoForm/AgeRestrictionInput";
import { CaptionInput } from "../../components/ArtworkInfoForm/CaptionInput";
import { FilesizeBar } from "../../components/ArtworkInfoForm/FilesizeBar";
import { TagsInput } from "../../components/ArtworkInfoForm/TagsInput";
import { TitleInput } from "../../components/ArtworkInfoForm/TitleInput";
import { ModalForm } from "../../components/ModalForm";
import {
  ageRestirctionToRating,
  ratingToAgeRestriction,
} from "../../contexts/ArtworkInformationContext";
import {
  MAX_FILESIZE,
  MAX_FILESIZE_MB,
} from "../../contexts/UploadArtworkContext";
import { useArtworkInformation } from "../../hooks/useArtworkInformation";
import { commitUpdateArtworkMutation } from "../../mutation/UpdateArtwork";
import { IllustReplacementInput } from "./IllustReplacementInput";
import { UpdateArtworkForm_artwork$key } from "./__generated__/UpdateArtworkForm_artwork.graphql";

interface Props {
  artworkKey: UpdateArtworkForm_artwork$key;
}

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
  const initialTagList = (artwork.tags?.edges || [])
    .map((edge) => {
      if (!edge?.node) {
        return "";
      }
      return edge.node.name;
    })
    .filter((tag) => tag !== "");
  const illusts = (artwork.illusts?.edges || []).flatMap((edge) =>
    edge?.node ? [edge.node] : [],
  );
  const {
    title,
    caption,
    tags,
    ageRestriction,
    setTitle,
    setCaption,
    setTags,
    setAgeRestriction,
  } = useArtworkInformation();

  const [show, setShow] = useState(false);
  const [isUpdating, setIsUpdating] = useState(false);
  const [updateErrors, setUpdateErrors] = useState<readonly Error[]>([]);
  // 画像のID → 差し替え後の画像
  const [replacements, setReplacements] = useState<Record<string, File>>({});
  const totalFilesize = useMemo(
    () => Object.values(replacements).reduce((sum, file) => sum + file.size, 0),
    [replacements],
  );
  const filesizeLimitExceeded = totalFilesize >= MAX_FILESIZE;

  const handleReplacementChange = useCallback(
    (illustId: string, file: File | undefined) => {
      setReplacements((current) => {
        const next = { ...current };
        if (file) {
          next[illustId] = file;
        } else {
          delete next[illustId];
        }
        return next;
      });
    },
    [],
  );

  const resetStates = useCallback(() => {
    // explicitly reset values
    setTitle(artwork.title || "");
    setCaption(artwork.caption || "");
    setTags(initialTagList);
    setAgeRestriction(ratingToAgeRestriction(artwork.rating));
    setReplacements({});
    setUpdateErrors([]);
  }, [
    artwork.caption,
    artwork.rating,
    artwork.title,
    initialTagList,
    setAgeRestriction,
    setCaption,
    setTags,
    setTitle,
  ]);

  const handleHide = useCallback(() => {
    if (isUpdating) {
      return;
    }
    setShow(false);
    resetStates();
  }, [isUpdating, resetStates]);

  const handleUpdate = useCallback(
    (e: React.FormEvent) => {
      e.preventDefault();

      const rating = ageRestirctionToRating(ageRestriction);

      const replacementEntries = Object.entries(replacements);

      setIsUpdating(true);
      setUpdateErrors([]);
      commitUpdateArtworkMutation(environment, {
        variables: {
          input: {
            id: artwork.id!,
            title,
            caption,
            tags,
            rating,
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
        onCompleted: (_resp, errors) => {
          setIsUpdating(false);
          if (errors && errors.length > 0) {
            setUpdateErrors(errors.map(({ message }) => new Error(message)));
            return;
          }

          setReplacements({});
          setShow(false);
        },
        onError: (error) => {
          setIsUpdating(false);
          setUpdateErrors([error]);
        },
      });
    },
    [
      ageRestriction,
      artwork.id,
      caption,
      environment,
      replacements,
      tags,
      title,
    ],
  );

  return (
    <>
      <Button variant="primary" onClick={() => setShow(true)}>
        情報の編集
      </Button>
      <ModalForm
        show={show}
        onHide={handleHide}
        onSubmit={handleUpdate}
        title="神絵の情報編集"
        size="xl"
        submittingLabel="保存中……"
        isSubmitting={isUpdating}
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
                  disabled={isUpdating}
                  onChange={(file) => handleReplacementChange(illust.id, file)}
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
        {updateErrors.map((error, i) => (
          <Alert key={i} variant="danger" className="mt-3">
            {error.message}
          </Alert>
        ))}
      </ModalForm>
    </>
  );
};
