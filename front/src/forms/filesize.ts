// nginxのclient_max_body_sizeに合わせる
export const MAX_FILESIZE_MB = 40;

// client_max_body_sizeより厳しめに制限する
export const MAX_FILESIZE = MAX_FILESIZE_MB * 0.95 * 1024 * 1024;

export const sumFilesize = (files: Blob[]): number =>
  files.reduce((sum, file) => sum + file.size, 0);
