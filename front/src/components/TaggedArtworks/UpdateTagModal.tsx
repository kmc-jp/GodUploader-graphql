import React, { useState } from "react";
import { Button, Form } from "react-bootstrap";
import { Controller, useForm } from "react-hook-form";
import { graphql } from "react-relay";
import { useFragment, useRelayEnvironment } from "react-relay";
import { useNavigate } from "react-router";

import { FormErrors } from "../../components/FormErrors";
import { ModalForm } from "../../components/ModalForm";
import { setSubmitError, submitMutation } from "../../forms/submitMutation";
import { commitUpdateTagMutation } from "../../mutation/UpdateTag";
import { taggedArtworksPath } from "../../util";
import { UpdateTagModal_tag$key } from "./__generated__/UpdateTagModal_tag.graphql";

interface UpdateTagModalProps {
  tagKey: UpdateTagModal_tag$key;
}

export const UpdateTagModal: React.FC<UpdateTagModalProps> = ({ tagKey }) => {
  const tag = useFragment(
    graphql`
      fragment UpdateTagModal_tag on Tag {
        id
        name
        canonicalName
      }
    `,
    tagKey,
  );
  const [show, setShow] = useState(false);
  const environment = useRelayEnvironment();
  const navigate = useNavigate();
  const {
    control,
    handleSubmit,
    reset,
    setError,
    formState: { errors },
  } = useForm({ defaultValues: { name: tag.name } });

  const handleShow = () => {
    // 前回の編集内容を破棄して、最新のタグ名から編集を始める
    reset({ name: tag.name });
    setShow(true);
  };

  const onSubmit = handleSubmit(async ({ name }) => {
    try {
      const { updateTag } = await submitMutation(
        commitUpdateTagMutation,
        environment,
        { variables: { input: { id: tag.id, name } } },
      );
      setShow(false);
      navigate(taggedArtworksPath(updateTag?.tag?.name ?? ""), {
        replace: true,
      });
    } catch (error) {
      setSubmitError(setError, error);
    }
  });

  return (
    <>
      <Button variant="primary" onClick={handleShow}>
        情報の編集
      </Button>
      <ModalForm
        show={show}
        onHide={() => setShow(false)}
        onSubmit={onSubmit}
        title="タグの情報編集"
      >
        <FormErrors errors={errors} />
        <Form.Label htmlFor="name">
          タグ名 <span className="text-danger">(必須)</span>
        </Form.Label>
        <Controller
          control={control}
          name="name"
          render={({ field }) => (
            <Form.Control
              type="text"
              id="name"
              required
              {...field}
              onChange={(e) => field.onChange(e.target.value.trim())}
            />
          )}
        />
      </ModalForm>
    </>
  );
};
