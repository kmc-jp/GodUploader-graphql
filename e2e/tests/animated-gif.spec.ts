import { readFileSync } from "node:fs";
import type { Locator } from "@playwright/test";

import {
  expect,
  fixtureImage,
  test,
  uniqueSuffix,
} from "../helpers/fixtures";

type DecodedImage = {
  type: string;
  width: number;
  height: number;
  frames: { color: string; duration: number }[];
};

/** fixtures/animated.gif (400x300) の各フレーム。1フレームごとに全体が1色で塗られている */
const FRAMES = [
  { color: "red", duration: 100 },
  { color: "green", duration: 200 },
  { color: "blue", duration: 300 },
];

/** 画面に表示されている画像を取得し、アニメーションの全フレームをブラウザ内で展開する */
const decodeDisplayedImage = (image: Locator): Promise<DecodedImage> =>
  image.evaluate(async (element) => {
    // <picture> の場合に、実際に表示されている方の画像を調べる
    const resp = await fetch((element as HTMLImageElement).currentSrc);
    const type = resp.headers.get("Content-Type") ?? "";
    const decoder = new ImageDecoder({ data: await resp.arrayBuffer(), type });
    await decoder.completed;
    await decoder.tracks.ready;

    // 減色などで色がわずかに変わることがあるので、おおまかな色の名前にする
    const colorName = ([r, g, b]: Uint8ClampedArray) => {
      if (r > 200 && g < 50 && b < 50) return "red";
      if (r < 50 && g > 200 && b < 50) return "green";
      if (r < 50 && g < 50 && b > 200) return "blue";
      return `rgb(${r}, ${g}, ${b})`;
    };

    const frames: DecodedImage["frames"] = [];
    let width = 0;
    let height = 0;
    for (let i = 0; i < decoder.tracks.selectedTrack!.frameCount; i++) {
      const { image: frame } = await decoder.decode({ frameIndex: i });
      width = frame.displayWidth;
      height = frame.displayHeight;

      const context = new OffscreenCanvas(width, height).getContext("2d")!;
      context.drawImage(frame, 0, 0);
      frames.push({
        color: colorName(
          context.getImageData(width / 2, height / 2, 1, 1).data,
        ),
        // マイクロ秒からミリ秒に変換する
        duration: (frame.duration ?? 0) / 1000,
      });
      frame.close();
    }
    return { type, width, height, frames };
  });

test.describe("アニメーションGIF", () => {
  test("アップロードでき、作品詳細ページとサムネイルの両方でアニメーションが保たれる", async ({
    page,
    kmcid,
    uploadArtwork,
  }) => {
    const title = `アニメーションGIF ${uniqueSuffix()}`;
    await uploadArtwork({ title, files: [fixtureImage("animated.gif")] });
    await expect(page.getByRole("heading", { name: title })).toBeVisible();

    // 作品詳細ページでは、元の大きさのままWebPに変換した画像が表示される
    const detailImage = page.locator(".carousel-item img");
    await expect(detailImage).toBeVisible();
    expect(await decodeDisplayedImage(detailImage)).toEqual({
      type: "image/webp",
      width: 400,
      height: 300,
      frames: FRAMES,
    });

    // 元のGIFもそのまま保存されている
    const originalURL = await detailImage.evaluate(
      (element) => (element as HTMLImageElement).src,
    );
    const original = await page.request.get(originalURL);
    expect(
      (await original.body()).equals(
        readFileSync(fixtureImage("animated.gif")),
      ),
    ).toBe(true);

    // 一覧では、縦横比を保ったまま高さ186pxに縮小したサムネイルが表示される
    await page.goto(`/users/${kmcid}`);
    const thumbnail = page.getByRole("img", { name: title });
    await expect(thumbnail).toBeVisible();
    expect(await decodeDisplayedImage(thumbnail)).toEqual({
      type: "image/gif",
      width: 248,
      height: 186,
      frames: FRAMES,
    });
  });
});
