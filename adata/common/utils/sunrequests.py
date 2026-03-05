# -*- coding: utf-8 -*-
"""
代理:https://jahttp.zhimaruanjian.com/getapi/

@desc: adata 请求工具类
@author: 1nchaos
@time:2023/3/30
@log: 封装请求次数
"""

import logging
import threading
import time
from urllib.parse import urlparse

import requests

# 配置日志
logger = logging.getLogger(__name__)


class SunProxy(object):
    _data = {}
    _instance_lock = threading.Lock()

    def __init__(self):
        pass

    def __new__(cls, *args, **kwargs):
        if not hasattr(SunProxy, "_instance"):
            with SunProxy._instance_lock:
                if not hasattr(SunProxy, "_instance"):
                    SunProxy._instance = object.__new__(cls)

    @classmethod
    def set(cls, key, value):
        cls._data[key] = value

    @classmethod
    def get(cls, key):
        return cls._data.get(key)

    @classmethod
    def delete(cls, key):
        if key in cls._data:
            del cls._data[key]


class RateLimiter(object):
    """
    频率限制器，基于域名的请求频率控制
    使用滑动窗口算法，平滑控制请求速率
    """
    def __init__(self):
        self._lock = threading.Lock()
        self._domain_requests = {}
        self._default_limit = 30  # 默认每分钟30次请求
        self._domain_limits = {}  # 域名特定的限制
        self._domain_intervals = {}  # 每个域名的最小请求间隔（秒）

    def set_limit(self, domain, limit):
        """
        设置特定域名的请求限制
        :param domain: 域名
        :param limit: 每分钟请求次数限制
        """
        with self._lock:
            self._domain_limits[domain] = limit
            # 计算最小请求间隔，确保请求均匀分布
            self._domain_intervals[domain] = 60.0 / limit if limit > 0 else 0

    def get_limit(self, domain):
        """
        获取域名的请求限制
        :param domain: 域名
        :return: 每分钟请求次数限制
        """
        return self._domain_limits.get(domain, self._default_limit)

    def _get_interval(self, domain):
        """
        获取域名的最小请求间隔
        :param domain: 域名
        :return: 最小请求间隔（秒）
        """
        return self._domain_intervals.get(domain, 60.0 / self._default_limit)

    def wait_if_needed(self, domain):
        """
        检查并等待，确保不超过频率限制
        使用滑动窗口算法，平滑控制请求速率
        :param domain: 域名
        """
        current_time = time.time()
        one_minute_ago = current_time - 60

        with self._lock:
            if domain not in self._domain_requests:
                self._domain_requests[domain] = []

            # 清理一分钟前的请求记录
            self._domain_requests[domain] = [t for t in self._domain_requests[domain] if t > one_minute_ago]

            # 获取当前域名的限制和间隔
            limit = self.get_limit(domain)
            min_interval = self._get_interval(domain)

            # 如果请求次数已达上限，等待到最早的请求超出窗口
            if len(self._domain_requests[domain]) >= limit:
                earliest_request = self._domain_requests[domain][0]
                wait_time = 60 - (current_time - earliest_request)
                if wait_time > 0:
                    logger.debug(f"Rate limit reached for {domain}, waiting {wait_time:.2f}s")
                    # 释放锁后再等待，避免阻塞其他域名
                    self._lock.release()
                    try:
                        time.sleep(wait_time)
                    finally:
                        self._lock.acquire()
                    current_time = time.time()
                    one_minute_ago = current_time - 60
                    # 重新清理过期记录
                    self._domain_requests[domain] = [t for t in self._domain_requests[domain] if t > one_minute_ago]

            # 检查是否需要添加额外延迟以实现平滑请求
            if self._domain_requests[domain]:
                last_request = self._domain_requests[domain][-1]
                time_since_last = current_time - last_request
                if time_since_last < min_interval:
                    extra_wait = min_interval - time_since_last
                    # 释放锁后再等待
                    self._lock.release()
                    try:
                        time.sleep(extra_wait)
                    finally:
                        self._lock.acquire()
                    current_time = time.time()

            # 记录本次请求时间
            self._domain_requests[domain].append(current_time)


class SunRequests(object):
    def __init__(self, sun_proxy: SunProxy = None) -> None:
        super().__init__()
        self.sun_proxy = sun_proxy
        self.rate_limiter = RateLimiter()

    def set_rate_limit(self, domain, limit):
        """
        设置特定域名的请求频率限制
        :param domain: 域名，例如 'push2.eastmoney.com'
        :param limit: 每分钟请求次数限制，默认30次
        :example:
            >>> from adata.common import requests
            >>> requests.set_rate_limit('push2.eastmoney.com', 20)  # 每分钟20次
            >>> requests.set_rate_limit('data.10jqka.com.cn', 10)   # 每分钟10次
        """
        self.rate_limiter.set_limit(domain, limit)
        logger.debug(f"Set rate limit for {domain}: {limit} requests/minute")

    def set_default_rate_limit(self, limit):
        """
        设置默认的请求频率限制
        :param limit: 每分钟请求次数限制
        :example:
            >>> from adata.common import requests
            >>> requests.set_default_rate_limit(20)  # 设置默认每分钟20次
        """
        self.rate_limiter._default_limit = limit
        logger.debug(f"Set default rate limit: {limit} requests/minute")

    def request(self, method='get', url=None, times=3, retry_wait_time=1588, proxies=None, wait_time=None, **kwargs):
        """
        简单封装的请求，参考requests，增加循环次数和次数之间的等待时间
        :param proxies: 代理配置
        :param method: 请求方法： get；post
        :param url: url
        :param times: 次数，int
        :param retry_wait_time: 重试等待时间，毫秒
        :param wait_time: 等待时间：毫秒；表示每个请求的间隔时间，在请求之前等待sleep，主要用于防止请求太频繁的限制。
        :param kwargs: 其它 requests 参数，用法相同
        :return: res
        """
        # 1. 解析URL获取域名
        parsed_url = urlparse(url)
        domain = parsed_url.netloc

        # 2. 检查频率限制
        self.rate_limiter.wait_if_needed(domain)

        # 3. 获取设置代理
        proxies = self.__get_proxies(proxies)
        # 4. 请求数据结果
        res = None
        for i in range(times):
            if wait_time:
                time.sleep(wait_time / 1000)
            res = requests.request(method=method, url=url, proxies=proxies, **kwargs)
            if res.status_code in (200, 404):
                return res
            time.sleep(retry_wait_time / 1000)
            if i == times - 1:
                return res
        return res

    def __get_proxies(self, proxies):
        """
        获取代理配置
        """
        if proxies is None:
            proxies = {}
        is_proxy = SunProxy.get('is_proxy')
        ip = SunProxy.get('ip')
        proxy_url = SunProxy.get('proxy_url')
        if not ip and is_proxy and proxy_url:
            ip = requests.get(url=proxy_url).text.replace('\r\n', '') \
                .replace('\r', '').replace('\n', '').replace('\t', '')
        if is_proxy and ip:
            proxies = {'https': f"http://{ip}", 'http': f"http://{ip}"}
        return proxies


sun_requests = SunRequests()
