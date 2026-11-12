"""Basit TCP yönlendirici: host'tan gelen bağlantıları iç ağdaki bir hedefe aktarır.

ops konteyneri yalnızca `internal: true` ağda olduğu için Docker onun portunu host'a
yayınlamaz; bu süreç iki ağa da bağlı olup ttyd'yi (WebSocket dahil) dışarı açar.

Kullanım: python tcp_forward.py <dinleme_portu> <hedef_host> <hedef_port>
"""
import asyncio
import sys


async def _pipe(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
    except (ConnectionError, OSError):
        pass
    finally:
        try:
            writer.close()
        except Exception:
            pass


async def main(listen_port: int, host: str, port: int) -> None:
    async def handle(c_reader, c_writer):
        try:
            u_reader, u_writer = await asyncio.open_connection(host, port)
        except OSError as e:
            print(f"tcp_forward: {host}:{port} erişilemedi: {e}", file=sys.stderr, flush=True)
            c_writer.close()
            return
        await asyncio.gather(_pipe(c_reader, u_writer), _pipe(u_reader, c_writer))

    server = await asyncio.start_server(handle, "0.0.0.0", listen_port)
    print(f"tcp_forward: :{listen_port} -> {host}:{port}", flush=True)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1]), sys.argv[2], int(sys.argv[3])))
