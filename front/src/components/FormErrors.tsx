import React from "react";
import { Alert } from "react-bootstrap";
import { FieldErrors, FieldValues } from "react-hook-form";

interface FormErrorsProps<T extends FieldValues> {
  errors: FieldErrors<T>;
  className?: string;
}

/** フォーム全体のエラー (setSubmitError で登録したもの) を表示する */
export const FormErrors = <T extends FieldValues>({
  errors,
  className,
}: FormErrorsProps<T>): React.ReactNode =>
  Object.entries(errors.root ?? {}).map(([key, error]) =>
    typeof error === "object" ? (
      <Alert key={key} variant="danger" className={className}>
        {error.message}
      </Alert>
    ) : null,
  );
