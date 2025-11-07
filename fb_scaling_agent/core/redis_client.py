"""
Cliente Redis para gerenciamento de estado e locks distribuídos.
Usado para coordenação entre instâncias e cache de dados.
"""

import json
import logging
import uuid
from typing import Optional, Any, Dict
from contextlib import contextmanager

import redis
from redis.exceptions import RedisError

from config import settings

logger = logging.getLogger(__name__)


class RedisClient:
    """
    Cliente Redis com suporte a locks distribuídos e operações JSON
    """

    def __init__(self):
        """Inicializa a conexão com o Redis"""
        try:
            self.client = redis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                db=settings.REDIS_DB,
                password=settings.REDIS_PASSWORD,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
            )

            # Testa a conexão
            self.client.ping()
            logger.info(f"Redis conectado: {settings.REDIS_HOST}:{settings.REDIS_PORT}")

        except RedisError as e:
            logger.error(f"Erro ao conectar ao Redis: {e}")
            raise

    def get_json(self, key: str) -> Optional[Dict[str, Any]]:
        """
        Busca e deserializa um valor JSON do Redis

        Args:
            key: Chave do valor

        Returns:
            Dicionário deserializado ou None se não existir
        """
        try:
            value = self.client.get(key)
            if value:
                return json.loads(value)
            return None
        except (RedisError, json.JSONDecodeError) as e:
            logger.error(f"Erro ao buscar chave '{key}' do Redis: {e}")
            return None

    def set_json(
        self,
        key: str,
        value: Dict[str, Any],
        ttl: Optional[int] = None
    ) -> bool:
        """
        Serializa e armazena um valor JSON no Redis

        Args:
            key: Chave do valor
            value: Dicionário a ser armazenado
            ttl: Tempo de vida em segundos (opcional)

        Returns:
            True se sucesso, False caso contrário
        """
        try:
            serialized = json.dumps(value, default=str)
            if ttl:
                self.client.setex(key, ttl, serialized)
            else:
                self.client.set(key, serialized)
            return True
        except (RedisError, TypeError) as e:
            logger.error(f"Erro ao armazenar chave '{key}' no Redis: {e}")
            return False

    def delete(self, key: str) -> bool:
        """
        Remove uma chave do Redis

        Args:
            key: Chave a ser removida

        Returns:
            True se a chave foi removida, False caso contrário
        """
        try:
            self.client.delete(key)
            return True
        except RedisError as e:
            logger.error(f"Erro ao deletar chave '{key}': {e}")
            return False

    def acquire_lock(
        self,
        key: str,
        timeout: int = 300,
        blocking: bool = True,
        blocking_timeout: Optional[int] = None
    ) -> Optional[str]:
        """
        Adquire um lock distribuído

        Args:
            key: Nome do lock (prefixado com 'lock:')
            timeout: Tempo de expiração do lock em segundos (padrão 5 minutos)
            blocking: Se True, aguarda o lock ser liberado
            blocking_timeout: Tempo máximo de espera em segundos

        Returns:
            Token do lock (UUID) se adquirido, None caso contrário
        """
        lock_key = f"lock:{key}"
        lock_token = str(uuid.uuid4())

        try:
            if blocking:
                # Tenta adquirir o lock em um loop com timeout
                start_time = None
                if blocking_timeout:
                    import time
                    start_time = time.time()

                while True:
                    acquired = self.client.set(
                        lock_key,
                        lock_token,
                        nx=True,  # Só seta se não existir
                        ex=timeout  # Expira em 'timeout' segundos
                    )

                    if acquired:
                        logger.debug(f"Lock '{key}' adquirido com token {lock_token}")
                        return lock_token

                    # Verifica timeout
                    if blocking_timeout and start_time:
                        import time
                        elapsed = time.time() - start_time
                        if elapsed >= blocking_timeout:
                            logger.warning(f"Timeout ao tentar adquirir lock '{key}'")
                            return None

                    # Aguarda um pouco antes de tentar novamente
                    import time
                    time.sleep(0.1)
            else:
                # Tenta adquirir uma única vez
                acquired = self.client.set(
                    lock_key,
                    lock_token,
                    nx=True,
                    ex=timeout
                )

                if acquired:
                    logger.debug(f"Lock '{key}' adquirido com token {lock_token}")
                    return lock_token
                else:
                    logger.debug(f"Lock '{key}' não está disponível")
                    return None

        except RedisError as e:
            logger.error(f"Erro ao adquirir lock '{key}': {e}")
            return None

    def release_lock(self, key: str, token: str) -> bool:
        """
        Libera um lock distribuído

        Args:
            key: Nome do lock (sem o prefixo 'lock:')
            token: Token retornado ao adquirir o lock

        Returns:
            True se o lock foi liberado, False caso contrário
        """
        lock_key = f"lock:{key}"

        try:
            # Script Lua para garantir que só liberamos se o token for o correto
            lua_script = """
            if redis.call("get", KEYS[1]) == ARGV[1] then
                return redis.call("del", KEYS[1])
            else
                return 0
            end
            """

            result = self.client.eval(lua_script, 1, lock_key, token)

            if result:
                logger.debug(f"Lock '{key}' liberado")
                return True
            else:
                logger.warning(f"Lock '{key}' não pôde ser liberado (token inválido ou expirado)")
                return False

        except RedisError as e:
            logger.error(f"Erro ao liberar lock '{key}': {e}")
            return False

    @contextmanager
    def lock(self, key: str, timeout: int = 300, blocking_timeout: Optional[int] = None):
        """
        Context manager para locks distribuídos

        Usage:
            with redis_client.lock("adset_123", timeout=60):
                # Código protegido pelo lock
                pass

        Args:
            key: Nome do lock
            timeout: Tempo de expiração do lock em segundos
            blocking_timeout: Tempo máximo de espera para adquirir o lock

        Raises:
            RuntimeError: Se não conseguir adquirir o lock
        """
        token = self.acquire_lock(key, timeout=timeout, blocking_timeout=blocking_timeout)

        if not token:
            raise RuntimeError(f"Não foi possível adquirir o lock '{key}'")

        try:
            yield token
        finally:
            self.release_lock(key, token)

    def get_campaign_state(self, adset_id: str) -> Optional[Dict[str, Any]]:
        """
        Busca o estado armazenado de uma campanha

        Args:
            adset_id: ID do adset

        Returns:
            Dicionário com o estado ou None
        """
        key = f"campaign_state:{adset_id}"
        return self.get_json(key)

    def set_campaign_state(
        self,
        adset_id: str,
        state: Dict[str, Any],
        ttl: int = 86400  # 24 horas
    ) -> bool:
        """
        Armazena o estado de uma campanha

        Args:
            adset_id: ID do adset
            state: Dicionário com o estado
            ttl: Tempo de vida em segundos (padrão 24h)

        Returns:
            True se sucesso, False caso contrário
        """
        key = f"campaign_state:{adset_id}"
        return self.set_json(key, state, ttl=ttl)

    def close(self):
        """Fecha a conexão com o Redis"""
        try:
            self.client.close()
            logger.info("Conexão com Redis fechada")
        except Exception as e:
            logger.error(f"Erro ao fechar conexão com Redis: {e}")
