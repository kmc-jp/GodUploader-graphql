import { FieldValues, UseFormSetError } from "react-hook-form";
import {
  Disposable,
  Environment,
  PayloadError,
  UploadableMap,
} from "relay-runtime";

interface CommitConfig<Variables, Response> {
  variables: Variables;
  uploadables?: UploadableMap;
  onCompleted?: (
    response: Response,
    errors: readonly PayloadError[] | null | undefined,
  ) => void;
  onError?: (error: Error) => void;
}

/** GraphQLのレスポンスにerrorsが含まれていたことを表すエラー */
class MutationPayloadError extends Error {
  constructor(readonly errors: readonly PayloadError[]) {
    super(errors.map(({ message }) => message).join("\n"));
  }
}

/**
 * src/mutation/ の commit 関数を実行し、完了を待つ。
 * handleSubmit のコールバックで await すると、送信中かどうかを formState.isSubmitting で判定できる
 */
export const submitMutation = <Variables, Response>(
  commit: (
    environment: Environment,
    config: CommitConfig<Variables, Response>,
  ) => Disposable,
  environment: Environment,
  config: Pick<CommitConfig<Variables, Response>, "variables" | "uploadables">,
): Promise<Response> =>
  new Promise((resolve, reject) => {
    commit(environment, {
      ...config,
      onCompleted: (response, errors) => {
        if (errors && errors.length > 0) {
          reject(new MutationPayloadError(errors));
          return;
        }
        resolve(response);
      },
      onError: reject,
    });
  });

/**
 * 送信時のエラーをフォーム全体のエラー (errors.root) として登録する。FormErrors で表示できる。
 * errors.root は次の送信時に React Hook Form が消去する
 */
export const setSubmitError = <T extends FieldValues>(
  setError: UseFormSetError<T>,
  error: unknown,
) => {
  const messages =
    error instanceof MutationPayloadError
      ? error.errors.map(({ message }) => message)
      : [error instanceof Error ? error.message : String(error)];

  messages.forEach((message, i) => {
    setError(`root.server${i}`, { type: "server", message });
  });
};
