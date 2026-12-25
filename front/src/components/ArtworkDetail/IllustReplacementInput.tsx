import React, { useEffect, useState } from "react";
import { Button } from "react-bootstrap";

interface IllustReplacementInputProps {
  /** 何枚目の画像か (1始まり) */
  number: number;
  thumbnailUrl: string;
  /** 差し替え後の画像。差し替えないときは undefined */
  file: File | undefined;
  disabled?: boolean;
  onChange: (file: File | undefined) => void;
}

export const IllustReplacementInput: React.FC<IllustReplacementInputProps> = ({
  number,
  thumbnailUrl,
  file,
  disabled = false,
  onChange,
}) => {
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  useEffect(() => {
    if (!file) {
      return;
    }

    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => {
      setPreviewUrl(null);
      URL.revokeObjectURL(url);
    };
  }, [file]);

  const handleFileChange: React.ChangeEventHandler<HTMLInputElement> = (e) => {
    const newFile = e.target.files?.[0];
    if (newFile) {
      onChange(newFile);
    }
    // 取り消した後に同じファイルを選び直せるようにする
    e.target.value = "";
  };

  return (
    <div style={{ width: 186 }}>
      <label
        className={file ? "card border-primary" : "card"}
        title="ここをタップして画像を差し替え"
        style={{ height: 186, cursor: disabled ? undefined : "pointer" }}
      >
        <img
          src={previewUrl ?? thumbnailUrl}
          alt=""
          className="w-100 h-100"
          style={{ objectFit: "contain" }}
        />
        <input
          type="file"
          className="visually-hidden"
          aria-label={`${number}枚目の画像を差し替える`}
          accept="image/gif,image/png,image/jpeg"
          disabled={disabled}
          onChange={handleFileChange}
        />
      </label>
      {file && (
        <Button
          variant="outline-secondary"
          size="sm"
          className="w-100 mt-1"
          aria-label={`${number}枚目の画像の差し替えを取り消す`}
          disabled={disabled}
          onClick={() => onChange(undefined)}
        >
          差し替えを取り消す
        </Button>
      )}
    </div>
  );
};
