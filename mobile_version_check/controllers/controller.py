
import requests
import re
from odoo import http
from odoo.http import request


class Controller(http.Controller):

    @http.route('/api/version-check', type='jsonrpc', auth='public', methods=['POST'], csrf=False)
    def mobile_app_version_check(self, **kw):
        platform = kw.get('platform')
        data = { 'isSuccess': True,'message': 'Success'}
        params = request.env['ir.config_parameter'].sudo()
        package_name_android = params.get_str('android_package_name')
        package_name_ios = params.get_str('ios_package_name')
        # Existing mobile clients receive the string "True" when enabled and false otherwise.
        force_update = 'True' if params.get_bool('force_update') else False
        if not package_name_android or not package_name_ios:
            return {
                'isSuccess': False,
                'message': "Error: Android or iOS package name not configured"
            }

        try:
            if platform == 'android':
                url = f"https://play.google.com/store/apps/details?id={package_name_android}&hl=en"
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/70.0.3538.77 Safari/537.36'
                }

                response = requests.get(url, headers=headers, timeout=10)
                match = re.search(r'\[\[\["([0-9]+(?:\.[0-9]+)+)"\]\]', response.text)
                if match:
                    data.update({
                        'storeVersion': match.group(1),
                        'storeUrl': url,
                        'packageName': package_name_android,
                        'forceUpdate': force_update

                    })
                else:
                    raise ValueError("Version not found in Android store page")

            elif platform == 'ios':
                url = f'https://itunes.apple.com/lookup?bundleId={package_name_ios}&country=us'
                response = requests.get(url, timeout=10)

                if response.status_code == 200 and response.json()['results']:
                    result = response.json()['results'][0]
                    data.update({
                        'storeVersion': result.get('version'),
                        'storeUrl': result.get('trackViewUrl'),
                        'packageName': package_name_ios,
                        'forceUpdate': force_update
                    })
                else:
                    raise ValueError("Version not found in iOS store response")

            else:
                raise ValueError("Unsupported platform")

        except Exception as e:
            data.update({
                'isSuccess': False,
                'message': f"Error: {str(e)}"
            })

        return data
