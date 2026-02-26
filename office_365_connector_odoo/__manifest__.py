# -*- coding: utf-8 -*-
###############################################################################
#
#    Cybrosys Technologies Pvt. Ltd.
#
#    Copyright (C) 2024-TODAY Cybrosys Technologies(<https://www.cybrosys.com>)
#    Author: Dhanya Babu (odoo@cybrosys.com)
#
#    This program is under the terms of the Odoo Proprietary License v1.0 (OPL-1)
#    It is forbidden to publish, distribute, sublicense, or sell copies of the
#    Software or modified copies of the Software.
#
#    THE SOFTWARE IS PROVIDED “AS IS”, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
#    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
#    FITNESS FOR A PARTICULAR PURPOSE AND NON INFRINGEMENT. IN NO EVENT SHALL
#    THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,DAMAGES OR OTHER
#    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE,ARISING
#    FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
#    DEALINGS IN THE SOFTWARE.
#
###############################################################################
{
    'name': 'Odoo Office 365 Connector',
    'version': '17.0.1.0.0',
    'category': 'Extra Tools',
    'summary': 'Import/Export Contacts, ToDo And Calendar Events in Odoo and '
               'Office 365, Odoo Office 365 Connector',
    'description': """Can access contacts, to-dos, and events from Office 365 
     using this app. Data can be imported and exported in both directions, and 
     it facilitates seamless synchronization and collaboration between the two 
     platforms.Odoo Office 365 Connector, Office 365""",
    'author': "Cybrosys Techno Solutions",
    'company': 'Cybrosys Techno Solutions',
    'maintainer': 'Cybrosys Techno Solutions',
    'website': "https://www.cybrosys.com",
    'depends': ['contacts', 'hr_holidays', 'crm'],
    'data': ['security/ir.model.access.csv',
             'data/office_365_connector_data.xml',
             'views/office_connector_views.xml',
             'views/res_partner_sync_views.xml',
             'views/office_contacts_views.xml',
             'views/res_partner_views.xml',
             'views/office_todo_views.xml',
             'views/office_365_connector_odoo_menu.xml'],
    'images': ['static/description/banner.jpg'],
    'license': 'OPL-1',
    'price': 66,
    'currency': 'EUR',
    'installable': True,
    'auto_install': False,
    'application': False,
}
