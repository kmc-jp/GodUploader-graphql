import React, { useState } from "react";
import { Button, Form } from "react-bootstrap";
import { useForm } from "react-hook-form";
import { graphql } from "react-relay";
import { useFragment, useRelayEnvironment } from "react-relay";

import { FormErrors } from "../../components/FormErrors";
import { ModalForm } from "../../components/ModalForm";
import { setSubmitError, submitMutation } from "../../forms/submitMutation";
import { commitUpdateAccountMutation } from "../../mutation/UpdateAccount";
import { UpdateInfoForm_account$key } from "./__generated__/UpdateInfoForm_account.graphql";

interface Props {
  account: UpdateInfoForm_account$key;
}

export const UpdateAccountModal: React.FC<Props> = ({ account: _account }) => {
  const environment = useRelayEnvironment();
  const account = useFragment(
    graphql`
      fragment UpdateInfoForm_account on Account {
        kmcid
        name
      }
    `,
    _account,
  );
  const [show, setShow] = useState(false);
  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors },
  } = useForm({ defaultValues: { name: account.name } });

  const handleShow = () => {
    // 前回の編集内容を破棄して、最新の表示名から編集を始める
    reset({ name: account.name });
    setShow(true);
  };

  const onSubmit = handleSubmit(async ({ name }) => {
    try {
      await submitMutation(commitUpdateAccountMutation, environment, {
        variables: { input: { name } },
      });
      setShow(false);
    } catch (error) {
      setSubmitError(setError, error);
    }
  });

  return (
    <>
      <div className="d-flex justify-content-center mb-2">
        <Button variant="primary" onClick={handleShow}>
          情報の編集
        </Button>
      </div>
      <ModalForm
        show={show}
        onHide={() => setShow(false)}
        onSubmit={onSubmit}
        title="絵師情報の編集"
      >
        <FormErrors errors={errors} />
        <div className="mb-3">
          <Form.Label htmlFor="kmcid">KMC-ID</Form.Label>
          <Form.Control type="text" id="kmcid" value={account.kmcid} disabled />
        </div>
        <div className="mb-3">
          <Form.Label htmlFor="title">
            表示名 <span className="text-danger">(必須)</span>
          </Form.Label>
          <Form.Control type="text" id="title" {...register("name")} required />
        </div>
      </ModalForm>
    </>
  );
};
