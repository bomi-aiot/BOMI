from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'robot_control'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
    ],
    install_requires=[
        'setuptools',
        'adafruit-circuitpython-motor',
        'adafruit-circuitpython-pca9685',
    ],
    zip_safe=True,
    maintainer='hyeon',
    maintainer_email='khyeon.dev@gmail.com',
    description='Jetson Orin Nano car-like motor and steering control',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        "console_scripts": [
            "keyboard_controller = robot_control.keyboard_controller:main",
            "motor_controller = robot_control.motor_controller:main",
        ],
    },
)
