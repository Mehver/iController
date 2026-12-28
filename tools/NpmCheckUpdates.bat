cd /d "%~dp0"
cd ../

docker run -it --rm ^
  -e COREPACK_ENABLE_DOWNLOAD_PROMPT=0 ^
  -v "%cd%:/docker" ^
  -w /docker ^
  node:22-bullseye sh -c "corepack enable && corepack prepare pnpm@11.17.0 --activate && cd app/frontend && npx -y npm-check-updates -u && pnpm install && pnpm run build" || exit /b 1

pause
