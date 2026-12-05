from pypdf import PdfReader
from transformers import AutoTokenizer
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from qdrant_client.http.exceptions import ResponseHandlingException
from qdrant_client.models import Distance, VectorParams
from dataclasses import dataclass
import hashlib
import os
import time
import uuid
MODEL_OUTPUT_VECTOR_LENGTH = 1024

@dataclass
class Chunker_config:
    chunk_size: int = 1024
    overlap: int = 100
    algorithm: str = "recursive"  # or "simple"
    db_url: str = None
    db_collection_name: str = None
    db_api_key: str = None
    qdrant_timeout: int = 60
    upsert_batch_size: int = 64


class Chunker:
    def __init__(self, config: Chunker_config, document_path: str):
        self.config = config
        self.document_path = document_path

    def chunk_by_recursive_split(self, file_path, save=False):
        reader = PdfReader(file_path)
        chunks = []

        all_text = ""
        for page_number, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            text = text.strip()
            if not text:
                continue
            all_text += text + " "

        # Overlap of overlap characters between chunks
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.config.chunk_size, chunk_overlap=self.config.overlap)
        texts = splitter.split_text(all_text)

        chunks += texts

        # save to json file
        if save:
            import json
            with open("chunks.json", "w", encoding="utf-8") as f:
                json.dump(chunks, f, ensure_ascii=False, indent=4)

        return chunks

    def make_chunk_id(self, text: str, source: str = "") -> str:
        try:
            # Gộp source (tên file) để cùng một đoạn văn ở hai file khác nhau không bị coi là trùng
            digest = hashlib.sha256(f"{source}\n{text}".encode("utf-8")).hexdigest()
            return str(uuid.UUID(digest[:32]))  # Qdrant chỉ nhận id là số nguyên hoặc UUID
        except Exception as e:
            print(f"Error occurred while generating chunk ID: {e}", "source:", source, "text:", text)
            return str(uuid.uuid4())

    def filter_new_chunks(
        self, qdrant_client: QdrantClient, chunks: list[dict], batch_size: int = 100
    ) -> list[dict]:
        """chunks: [{"id": ..., "text": ..., ...}]. Trả về các chunk chưa có trong DB."""
        if not chunks:
            return []

        existing_ids: set[str] = set()
        for start in range(0, len(chunks), batch_size):
            batch_ids = [c["id"] for c in chunks[start : start + batch_size]]
            existing = qdrant_client.retrieve(
                collection_name=self.config.db_collection_name,
                ids=batch_ids,
                with_payload=False,
                with_vectors=False,
            )
            existing_ids.update(str(p.id) for p in existing)
        return [c for c in chunks if c["id"] not in existing_ids]

    def _upsert_batch_with_retry(
        self,
        qdrant_client: QdrantClient,
        points: list[dict],
        max_retries: int = 3,
    ) -> None:
        """Upsert a batch of points to Qdrant, retrying on transient timeout/transport errors."""
        for attempt in range(max_retries):
            try:
                qdrant_client.upsert(
                    collection_name=self.config.db_collection_name,
                    points=points,
                )
                return
            except ResponseHandlingException:
                if attempt == max_retries - 1:
                    raise
                time.sleep(2 ** attempt)

    def create_and_save_embeddings(self, model_name="AITeamVN/Vietnamese_Embedding"):
        model = SentenceTransformer(
                    model_name, cache_folder="./models")
        
        model.max_seq_length = 2048
        AutoTokenizer.from_pretrained(model_name)
        
        qdrant_client = QdrantClient(
            url=self.config.db_url,
            api_key=self.config.db_api_key,
            timeout=self.config.qdrant_timeout,
        )
        
        collections = qdrant_client.get_collections()
        print(collections)
        
        if self.config.db_collection_name not in [c.name for c in collections.collections]:
            qdrant_client.create_collection(
                collection_name=self.config.db_collection_name,
                vectors_config=VectorParams(
                    size=MODEL_OUTPUT_VECTOR_LENGTH, distance=Distance.COSINE),
            )
                    
        for file_name in os.listdir("."):
            if file_name.endswith(".pdf"):
                print(f"Processing file: {file_name}")
                chunks = self.chunk_by_recursive_split(file_name, save=True)
                print(f"Number of chunks for {file_name}: {len(chunks)}")

                chunk_records = [
                    {
                        "id": self.make_chunk_id(text, source=file_name),
                        "text": text,
                        "source": file_name,
                    }
                    for text in chunks
                ]
                new_chunks = self.filter_new_chunks(qdrant_client, chunk_records)
                if not new_chunks:
                    print(f"All {len(chunks)} chunks for {file_name} already exist in Qdrant, skipping.")
                    continue

                print(f"Encoding and upserting {len(new_chunks)} new chunks for {file_name}...")
                doc_embedding = model.encode(
                    [c["text"] for c in new_chunks],
                    show_progress_bar=True,
                    convert_to_numpy=True,
                )

                points = [
                    {
                        "id": chunk["id"],
                        "vector": embedding.tolist(),
                        "payload": {"text": chunk["text"], "source": chunk["source"]},
                    }
                    for chunk, embedding in zip(new_chunks, doc_embedding)
                ]

                batch_size = self.config.upsert_batch_size
                for start in range(0, len(points), batch_size):
                    self._upsert_batch_with_retry(
                        qdrant_client, points[start : start + batch_size]
                    )
                    
        print("Embeddings saved to Qdrant collection:", self.config.db_collection_name)
        
def main(args: dict = None):
    config = Chunker_config(
        chunk_size=1024,
        overlap=100,
        algorithm="recursive",
        db_url=args.get("db_url", os.getenv("DB_URL")),
        db_collection_name=args.get("db_collection_name", os.getenv("DB_COLLECTION_NAME")),
        db_api_key=args.get("db_api_key", os.getenv("DB_API_KEY"))
    )
    
    document_path = "../../documents"  # Replace with your document path
    chunker = Chunker(config=config, document_path=document_path)
    chunker.create_and_save_embeddings()
    
# if __name__ == "__main__":
#     import dotenv
#     main()      