import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import React, { Suspense, useContext } from "react";
import { RelayEnvironmentProvider } from "react-relay";
import { MemoryRouter } from "react-router";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";

import { DrawingContext } from "../../contexts/TegakiDU/DrawingContext";
import { Sidebar } from "./Sidebar";

/** 投稿のたびに、キャンバスの内容として blobs を順番に返す */
const renderSidebar = (blobs: Blob[]) => {
  const environment = createMockEnvironment();
  for (let i = 0; i < 10; i++) {
    environment.mock.queueOperationResolver((operation) =>
      operation.request.node.params.operationKind === "mutation"
        ? null
        : MockPayloadGenerator.generate(operation, {
            Account: () => ({ kmcid: "testuser" }),
          }),
    );
  }
  const executeMutation = vi.spyOn(environment, "executeMutation");
  const setIsPosting = vi.fn();
  const queue = blobs.slice();

  const Wrapper = () => {
    const value = useContext(DrawingContext);
    return (
      <DrawingContext.Provider
        value={{
          ...value,
          setIsPosting,
          toBlob: async () => queue.shift() ?? null,
        }}
      >
        <Sidebar />
      </DrawingContext.Provider>
    );
  };
  render(
    <MemoryRouter>
      <RelayEnvironmentProvider environment={environment}>
        <Suspense fallback={<div>Loading...</div>}>
          <Wrapper />
        </Suspense>
      </RelayEnvironmentProvider>
    </MemoryRouter>,
  );
  return { environment, executeMutation, setIsPosting };
};

const openModal = async () => {
  await userEvent.click(
    await screen.findByRole("button", { name: "アップロード" }),
  );
  return within(await screen.findByRole("dialog"));
};

// happy-dom の Blob は type を自身のプロパティとして持ち、type が同じだと React Hook Form に
// 同じ値とみなされるので、type を変えて区別する。ブラウザの Blob は参照で比較される (e2e/tests/tegaki.spec.ts で確認)
const makeBlob = (type = "image/png") => new Blob(["(binary)"], { type });

describe("手書き投稿", () => {
  it("描いた絵に tegaki_du タグを付けて投稿できる", async () => {
    const blob = makeBlob();
    const { executeMutation } = renderSidebar([blob]);
    const dialog = await openModal();

    await userEvent.type(
      dialog.getByRole("textbox", { name: /タイトル/ }),
      "落書き",
    );
    await userEvent.click(dialog.getByRole("radio", { name: "全年齢" }));
    await userEvent.click(
      dialog.getByRole("button", { name: "アップロードする" }),
    );

    await waitFor(() => expect(executeMutation).toHaveBeenCalledTimes(1));
    const { operation, uploadables } = executeMutation.mock.calls[0][0];
    expect(operation.request.variables.input).toEqual({
      title: "落書き",
      caption: "",
      tags: ["tegaki_du"],
      files: [null],
      rating: "safe",
      shareOption: "NONE",
      twitterShareOption: { share: false, username: "testuser" },
      channelIds: ["C039TN7Q1"],
    });
    expect(Object.keys(uploadables!)).toEqual(["variables.input.files.0"]);
    expect(uploadables!["variables.input.files.0"]).toBe(blob);
  });

  it("閉じて描き直してから開くと、入力は残ったまま新しい絵だけが投稿される", async () => {
    const redrawn = makeBlob("image/webp");
    const { executeMutation, setIsPosting } = renderSidebar([
      makeBlob(),
      redrawn,
    ]);
    let dialog = await openModal();
    await userEvent.type(
      dialog.getByRole("textbox", { name: /タイトル/ }),
      "落書き",
    );
    await userEvent.type(
      dialog.getByRole("textbox", { name: /キャプション/ }),
      "メモ",
    );
    await userEvent.click(dialog.getByRole("radio", { name: "R-18" }));
    await userEvent.click(
      dialog.getByRole("checkbox", { name: /Slackに通知する/ }),
    );
    await userEvent.click(
      dialog.getByRole("checkbox", { name: /サムネイルを表示する/ }),
    );
    await userEvent.click(dialog.getAllByRole("button", { name: "Close" })[0]);
    await waitFor(() =>
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
    );
    expect(setIsPosting).toHaveBeenLastCalledWith(false);

    dialog = await openModal();
    expect(dialog.getByRole("textbox", { name: /タイトル/ })).toHaveValue(
      "落書き",
    );
    expect(dialog.getByRole("textbox", { name: /キャプション/ })).toHaveValue(
      "メモ",
    );
    expect(dialog.getByRole("radio", { name: "R-18" })).toBeChecked();
    expect(
      dialog.getByRole("checkbox", { name: /Slackに通知する/ }),
    ).toBeChecked();
    expect(
      dialog.getByRole("checkbox", { name: /サムネイルを表示する/ }),
    ).not.toBeChecked();
    await userEvent.click(
      dialog.getByRole("button", { name: "アップロードする" }),
    );

    await waitFor(() => expect(executeMutation).toHaveBeenCalledTimes(1));
    const { operation, uploadables } = executeMutation.mock.calls[0][0];
    expect(operation.request.variables.input).toMatchObject({
      title: "落書き",
      caption: "メモ",
      rating: "r_18",
      shareOption: "SHARE_TO_SLACK",
      files: [null],
    });
    expect(uploadables!["variables.input.files.0"]).toBe(redrawn);
  });

  it("投稿に失敗するとエラーが表示される", async () => {
    const { environment, executeMutation } = renderSidebar([makeBlob()]);
    const dialog = await openModal();
    await userEvent.type(
      dialog.getByRole("textbox", { name: /タイトル/ }),
      "落書き",
    );
    await userEvent.click(dialog.getByRole("radio", { name: "全年齢" }));
    await userEvent.click(
      dialog.getByRole("button", { name: "アップロードする" }),
    );
    await waitFor(() => expect(executeMutation).toHaveBeenCalledTimes(1));
    await act(async () =>
      environment.mock.rejectMostRecentOperation(new Error("失敗しました")),
    );

    expect(await dialog.findByText("失敗しました")).toBeInTheDocument();
    expect(
      dialog.getByRole("button", { name: "アップロードする" }),
    ).toBeEnabled();
  });
});
