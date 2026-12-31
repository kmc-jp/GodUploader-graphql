import { expect, test, uniqueSuffix } from "../helpers/fixtures";
import { type RecordedRequest, slackMessageText } from "../helpers/mockServer";

const CHANNEL_IDS = {
  graphics: "C039TN7Q1",
  general: "C012AB3CD",
  random: "C061EG9T2",
} as const;

type SlackBlock = { type: string; image_url?: string; text?: { text: string } };

const blocksOf = (req: RecordedRequest): SlackBlock[] => {
  const attachments = req.params.attachments as { blocks: SlackBlock[] }[];
  return attachments.flatMap((a) => a.blocks);
};

test.describe("Slackへの共有", () => {
  test("投稿先チャンネルの選択肢がSlackのチャンネル一覧から作られる", async ({
    page,
  }) => {
    await page.goto("/artwork/new");
    await page.getByLabel("Slackに通知する").check();

    // タグ入力欄 (datalist付き) も combobox になるので select 要素で探す
    const select = page.locator("select").first();
    // 既定の投稿先は #graphics
    await expect(select).toHaveValue(CHANNEL_IDS.graphics);
    await expect(select.locator("option")).toHaveText([
      "チャンネルを選択してください",
      "general",
      "graphics",
      "random",
    ]);
  });

  test("サムネイル付きで共有すると、Gyazoに画像をアップロードしてから選択した全チャンネルに投稿する", async ({
    page,
    baseURL,
    kmcid,
    mockServer,
    uploadArtwork,
  }) => {
    const title = `Slack共有テスト ${uniqueSuffix()}`;
    await uploadArtwork({
      title,
      caption: "サムネイル付き",
      slack: { channels: ["graphics", "random"], showThumbnail: true },
    });
    await expect(page.getByRole("heading", { name: title })).toBeVisible();

    // Gyazo
    const gyazoRequests = (
      await mockServer.requests({ service: "gyazo", endpoint: "upload" })
    ).filter((r) => r.params.title === `GodIllustUploader ${kmcid}`);
    expect(gyazoRequests).toHaveLength(1);
    expect(gyazoRequests[0].params.referer_url).toBe(
      new URL(`/users/${kmcid}`, baseURL).toString(),
    );
    expect(gyazoRequests[0].headers.Authorization).toEqual([
      "Bearer gyazo-e2e-dummy",
    ]);
    expect(gyazoRequests[0].files).toEqual([
      expect.objectContaining({ field: "imagedata" }),
    ]);

    // Slack
    const messages = (
      await mockServer.requests({
        service: "slack",
        endpoint: "chat.postMessage",
      })
    ).filter((r) => slackMessageText(r).includes(title));
    expect(messages.map((m) => m.params.channel).sort()).toEqual(
      [CHANNEL_IDS.graphics, CHANNEL_IDS.random].sort(),
    );

    for (const message of messages) {
      expect(message.headers.Authorization).toEqual(["Bearer xoxb-e2e-dummy"]);
      expect(message.params.text).toBe(
        `${kmcid}が新たな絵をアップロードなさいました！`,
      );

      const blocks = blocksOf(message);
      expect(blocks[0].text?.text).toContain(`*${title}*`);
      expect(blocks[0].text?.text).toContain("サムネイル付き");

      // Gyazoにアップロードした画像のURLが埋め込まれ、実際に取得できる
      const imageBlock = blocks.find((b) => b.type === "image");
      expect(imageBlock?.image_url).toMatch(/\/gyazo\/images\/[0-9a-f]+\.png$/);
      const imageResp = await page.request.get(imageBlock!.image_url!);
      expect(imageResp.status()).toBe(200);
      expect(imageResp.headers()["content-type"]).toBe("image/png");
    }
  });

  test("サムネイル無しで共有すると、Gyazoにはアップロードせずに投稿する", async ({
    page,
    kmcid,
    mockServer,
    uploadArtwork,
  }) => {
    const title = `サムネイル無し ${uniqueSuffix()}`;
    await uploadArtwork({ title, slack: { showThumbnail: false } });
    await expect(page.getByRole("heading", { name: title })).toBeVisible();

    const gyazoRequests = (
      await mockServer.requests({ service: "gyazo" })
    ).filter((r) => r.params.title === `GodIllustUploader ${kmcid}`);
    expect(gyazoRequests).toHaveLength(0);

    const messages = (
      await mockServer.requests({
        service: "slack",
        endpoint: "chat.postMessage",
      })
    ).filter((r) => slackMessageText(r).includes(title));
    expect(messages).toHaveLength(1);
    expect(messages[0].params.channel).toBe(CHANNEL_IDS.graphics);
    expect(blocksOf(messages[0]).some((b) => b.type === "image")).toBe(false);
  });

  test("Slackに通知しない場合は投稿しない", async ({
    page,
    mockServer,
    uploadArtwork,
  }) => {
    const title = `通知なし ${uniqueSuffix()}`;
    await uploadArtwork({ title });
    await expect(page.getByRole("heading", { name: title })).toBeVisible();

    const messages = (
      await mockServer.requests({
        service: "slack",
        endpoint: "chat.postMessage",
      })
    ).filter((r) => slackMessageText(r).includes(title));
    expect(messages).toHaveLength(0);
  });

  test("Slackへの投稿が失敗しても作品のアップロードは成功し、警告が表示される", async ({
    page,
    mockServer,
    uploadArtwork,
  }) => {
    await mockServer.addStub({
      service: "slack",
      endpoint: "chat.postMessage",
      status: 500,
      body: { ok: false, error: "fatal_error" },
      times: 1,
    });

    const title = `Slack障害 ${uniqueSuffix()}`;
    await uploadArtwork({ title, slack: { showThumbnail: false } });
    await expect(page.getByRole("heading", { name: title })).toBeVisible();

    const messages = (
      await mockServer.requests({
        service: "slack",
        endpoint: "chat.postMessage",
      })
    ).filter((r) => slackMessageText(r).includes(title));
    expect(messages).toHaveLength(1);

    const warning = page.getByRole("alert");
    await expect(warning).toContainText(
      "作品を投稿しましたが、一部の処理に失敗しました",
    );
    await expect(warning).toContainText(
      "Slackの #graphics への共有に失敗しました",
    );
    await expect(warning).toBeInViewport();

    // 別のページに遷移しても、閉じるまでは表示され続ける
    await page.getByRole("link", { name: /God Illust Uploader/ }).click();
    await expect(page).toHaveURL("/");
    await expect(warning).toBeVisible();
    await warning.getByRole("button", { name: "警告を閉じる" }).click();
    await expect(warning).toBeHidden();
  });

  test("サムネイルの準備に失敗しても、サムネイル無しで共有され、警告が表示される", async ({
    page,
    mockServer,
    uploadArtwork,
  }) => {
    await mockServer.addStub({
      service: "gyazo",
      endpoint: "upload",
      status: 500,
      body: { message: "error" },
      times: 1,
    });

    const title = `Gyazo障害 ${uniqueSuffix()}`;
    await uploadArtwork({ title, slack: { showThumbnail: true } });
    await expect(page.getByRole("heading", { name: title })).toBeVisible();
    await expect(page.getByRole("alert")).toContainText(
      "Slackへの共有にサムネイルを付けられませんでした",
    );

    const messages = (
      await mockServer.requests({
        service: "slack",
        endpoint: "chat.postMessage",
      })
    ).filter((r) => slackMessageText(r).includes(title));
    expect(messages).toHaveLength(1);
    expect(blocksOf(messages[0]).some((b) => b.type === "image")).toBe(false);
  });
});
