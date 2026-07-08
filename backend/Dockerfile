FROM python:3.11-slim

# Lean POC image: omit optional document/media runtimes.
# PPTX conversion, browser screenshots, audio transcoding, and stdio MCP helpers
# are intentionally left out to keep the image small.

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Stamp the image with the git SHA for deploy verification.
# Note: This ARG busts the Docker cache from this point onward, ensuring
# the staging copy and later layers are re-run. The COPY . . layer above
# is already invalidated naturally whenever source files change.
ARG GIT_SHA=unknown
RUN echo "$GIT_SHA" > /app/.deploy_sha

# Stage prompt files so entrypoint can copy them into the mounted volume.
# The data/ volume mount would shadow the baked-in data/ directory, so we
# keep a pristine copy under /_prompts_staging/ to seed the volume on first run.
RUN cp -r data/prompts /app/_prompts_staging

# Create data directories (will be overlaid by volume mount)
RUN mkdir -p data/prompts data/projects data/tasks data/temp

# Make entrypoint executable
RUN chmod +x entrypoint.sh

EXPOSE 5001

ENTRYPOINT ["./entrypoint.sh"]
