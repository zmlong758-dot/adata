# -*- coding: utf-8 -*-
"""
@desc: 测试频率限制功能
@author: 1nchaos
@time: 2026/3/5
@log: 测试频率限制
"""
import os
import sys
import time

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from adata.common.utils import requests as sun_requests


def test_rate_limit():
    """
    测试频率限制功能
    """
    # 设置测试域名的限制为5次/分钟
    test_domain = "www.example.com"
    sun_requests.set_rate_limit(test_domain, 5)
    
    print(f"测试域名: {test_domain}")
    print(f"设置的限制: 5次/分钟")
    print("开始测试...")
    
    # 记录开始时间
    start_time = time.time()
    
    # 发送6次请求，应该在第6次时触发等待
    for i in range(6):
        current_time = time.time() - start_time
        print(f"发送第{i+1}次请求，耗时: {current_time:.2f}秒")
        # 使用测试URL
        url = f"https://{test_domain}"
        try:
            response = sun_requests.request('get', url, times=1)
            print(f"请求状态码: {response.status_code}")
        except Exception as e:
            print(f"请求失败: {e}")
        # 短暂休眠，模拟实际使用场景
        time.sleep(0.1)
    
    # 计算总耗时
    total_time = time.time() - start_time
    print(f"测试完成，总耗时: {total_time:.2f}秒")
    print("如果总耗时接近60秒，则频率限制功能正常工作")


if __name__ == "__main__":
    test_rate_limit()
