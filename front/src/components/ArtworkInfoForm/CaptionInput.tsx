import React from "react";
import { Form } from "react-bootstrap";
import { useFormContext } from "react-hook-form";

import { ArtworkInformationValues } from "../../forms/artworkInformation";

export const CaptionInput: React.FC = () => {
  const { register } = useFormContext<ArtworkInformationValues>();

  return (
    <>
      <Form.Label htmlFor="caption">キャプション</Form.Label>
      <Form.Control as="textarea" id="caption" {...register("caption")} />
    </>
  );
};
