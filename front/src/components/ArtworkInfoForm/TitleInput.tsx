import React from "react";
import { Form } from "react-bootstrap";
import { useFormContext } from "react-hook-form";

import { ArtworkInformationValues } from "../../forms/artworkInformation";

export const TitleInput: React.FC = () => {
  const { register } = useFormContext<ArtworkInformationValues>();

  return (
    <>
      <Form.Label htmlFor="title">
        タイトル <span className="text-danger">(必須)</span>
      </Form.Label>
      <Form.Control type="text" id="title" {...register("title")} required />
    </>
  );
};
