import React, { useEffect } from "react";

// index.html の <title> と揃える
const SITE_TITLE = "God Illust Uploader";

interface PageTitleProps {
  title: string;
}

/**
 * 表示されている間だけ、ページのタイトルを `${title} - God Illust Uploader` にする。
 *
 * サスペンドなどで破棄された描画の影響を受けないよう、描画中ではなくエフェクトで変更する。
 * React 19 の <title> は、index.html の <title> と重複して後ろに追加され、
 * ブラウザには先にある方が使われてしまうため利用していない。
 */
export const PageTitle: React.FC<PageTitleProps> = ({ title }) => {
  useEffect(() => {
    document.title = `${title} - ${SITE_TITLE}`;
    return () => {
      document.title = SITE_TITLE;
    };
  }, [title]);

  return null;
};
