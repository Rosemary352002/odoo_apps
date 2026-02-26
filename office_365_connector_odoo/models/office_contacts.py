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
from odoo import fields, models


class OfficeContacts(models.Model):
    """ Class to create office_contacts model and to store the contacts
    importing from office 365 """
    _name = "office.contacts"
    _description = "Office Contacts"

    connector_id = fields.Many2one('office.connector',
                                   string="Office Connector",
                                   help="Relational field to connect model"
                                        "office_connector")
    name = fields.Char(string="Name", help="Name of the contact")
    partner_id = fields.Many2one('res.partner',
                                 string="Partner ID",
                                 help="Partner id if the contact is a partner")
    function = fields.Char(string="Job", help="Job of the contact person")
    company = fields.Char(string="Company", help="Company name")
    department = fields.Char(string="Department",
                             help="Department of the contact person")
    mobile = fields.Char(string="Mobile No.",
                         help="Mobile number of the contact person")
    email = fields.Char(string="Email", help="Email ID of the contact person")
    office_365_contact = fields.Char(string="Office365 Contact ID",
                                     help="ID of the contact in Office365")
    comment = fields.Text(string="Notes", help='Notes about the contacts')
    street = fields.Char(string="Street", help='Name of the street.')
    city = fields.Char(string="City", help='Name of the city.')
    state_id = fields.Many2one('res.country.state', string="State",
                               help='Name of the state.')
    country_id = fields.Many2one('res.country', string="Country",
                                 help='Name of the country.')
    zip = fields.Char(string="ZIP", help='ZIP Number.')
