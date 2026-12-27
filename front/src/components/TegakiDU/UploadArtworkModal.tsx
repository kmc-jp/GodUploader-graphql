import React, { useContext, useState, useEffect } from "react";
import { FormProvider } from "react-hook-form";
import { graphql } from "react-relay";
import { useLazyLoadQuery } from "react-relay";

import { DrawingContext } from "../../contexts/TegakiDU/DrawingContext";
import { useUploadArtworkForm } from "../../forms/uploadArtwork";
import { AgeRestrictionInput } from "../ArtworkInfoForm/AgeRestrictionInput";
import { CaptionInput } from "../ArtworkInfoForm/CaptionInput";
import { ShareInput } from "../ArtworkInfoForm/ShareInput";
import { TagsInput } from "../ArtworkInfoForm/TagsInput";
import { TitleInput } from "../ArtworkInfoForm/TitleInput";
import { FormErrors } from "../FormErrors";
import { ModalForm } from "../ModalForm";
import { UploadArtworkModalQuery } from "./__generated__/UploadArtworkModalQuery.graphql";

interface Props {
  blob?: Blob;
}

export const UploadArtworkModal: React.FC<Props> = ({ blob }) => {
  const { viewer } = useLazyLoadQuery<UploadArtworkModalQuery>(
    graphql`
      query UploadArtworkModalQuery {
        viewer {
          kmcid
        }
      }
    `,
    {},
    { fetchPolicy: "store-or-network" },
  );
  const { form, onSubmit } = useUploadArtworkForm({
    tags: ["tegaki_du"],
    twitterUserName: viewer?.kmcid ?? "",
  });
  const {
    setValue,
    formState: { errors, isSubmitting },
  } = form;
  const { setIsPosting } = useContext(DrawingContext);
  const [show, setShow] = useState(false);

  useEffect(() => {
    if (blob) {
      setValue("files", [{ file: blob }]);
      setShow(true);
    }
  }, [blob, setValue]);

  const handleHide = () => {
    setShow(false);
    setIsPosting(false);
  };

  return (
    <FormProvider {...form}>
      <ModalForm
        show={show}
        onHide={handleHide}
        onSubmit={onSubmit}
        title="画像のアップロード"
        size="lg"
        isSubmitting={isSubmitting}
        submitLabel="アップロードする"
        submittingLabel="アップロード中……"
      >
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
        <ShareInput />
        <FormErrors errors={errors} />
      </ModalForm>
    </FormProvider>
  );
};
