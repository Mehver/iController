docker run -it --rm ^
  -e COREPACK_ENABLE_DOWNLOAD_PROMPT=0 ^
  -p 5173:5173 ^
  -v "%cd%\..\..:/docker" ^
  -w /docker/app/frontend ^
  node:22-bullseye ^
  bash -c "corepack enable && corepack prepare pnpm@11.17.0 --activate && pnpm install --frozen-lockfile && bash"

pause
