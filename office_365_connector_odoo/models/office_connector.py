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
#    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
#    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
#    FITNESS FOR A PARTICULAR PURPOSE AND NON INFRINGEMENT. IN NO EVENT SHALL
#    THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,DAMAGES OR OTHER
#    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE,ARISING
#    FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
#    DEALINGS IN THE SOFTWARE.
#
###############################################################################
import json
import logging
import pytz
import re
import requests
from datetime import datetime, timedelta

import werkzeug
from werkzeug import urls
from odoo import fields, models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)
OFFICE_SCOPE = [
    'Contacts.ReadWrite Tasks.Read Tasks.ReadWrite Calendars.Read '
    'Calendars.ReadWrite']
processed_contacts = []
processed_tasks = []
processed_events = []


class OfficeConnector(models.Model):
    """ Class to connect odoo with office 365 and exchange data """
    _name = "office.connector"
    _description = "Office Connector"

    name = fields.Char(string="Name", help="Name for the connection")
    contacts_ids = fields.One2many(
        'office.contacts', 'connector_id',
        readonly=True, help="Relational field for office connector")
    client_id = fields.Char(string="Client ID", copy=False,
                            help="Client ID from Azure portal", required=True)
    client_secret = fields.Char(string="Client Secret", copy=False,
                                help="Client Secret from Azure portal",
                                required=True)
    access_token = fields.Char(string="Access Token",
                               help="Office 365 access token")
    token_expires_at = fields.Datetime(
        string="Token Expires At",
        help="When the current access token expires"
    )
    state = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('connected', 'Connected')], default='draft',
        help="State for odoo connection with office 365"
    )
    is_sync_contact = fields.Boolean(
        string="Sync Contacts",
        help="Enable if you want to sync office 365 contacts")
    is_sync_task = fields.Boolean(
        string="Sync Task",
        help="Enable if you want to sync office 365 tasks")
    is_export_error = fields.Boolean(string="Export Error",
                                     help="To denote if there any error in "
                                          "exporting contacts")
    is_task_export_error = fields.Boolean(string="Task Export Error",
                                          help="To denote if there any error "
                                               "in exporting tasks")
    is_event_push_error = fields.Boolean(string="Event Push Error Flag",
                                         help="To denote if there any error "
                                              "while pushing events")
    is_imported_min_one = fields.Boolean(string="Imported Minimum One Contact",
                                         help="To denote is there at least one"
                                              "contact imported")
    user_id = fields.Many2one('res.users', string="User",
                              default=lambda self: self.env.user.id,
                              required=True,
                              help="The person to whom task assigned")
    todo_ids = fields.One2many('office.todo',
                               'connect_id', readonly=True,
                               help="Relational field to connect with model "
                                    "office_todo")

    def action_generate_token(self):
        """Function to initiate the generation of access token from Office 365
        and to lead to an url to get access """
        authority = \
            'https://login.microsoftonline.com/common/oauth2/v2.0/authorize'
        base_url = self.env['ir.config_parameter'].get_param('web.base.url')
        action_id = self.env.ref(
            'office_365_connector_odoo.office_connector_view_form').id
        redirect_url = base_url + ('/web#id=%d&action=%d&view_type=form&model'
                                   '=%s') % (self.id, action_id,
                                             'office.connector')
        state = {
            'office_connector_id': self.id,
            'url_return': redirect_url
        }
        # Function url_encode returns encoded url string
        encoded_params = werkzeug.urls.url_encode({
            'response_type': 'code',
            'client_id': self.client_id,
            'scope': OFFICE_SCOPE,
            'redirect_uri': base_url + '/office/auth',
            'state': json.dumps(state),
            'prompt': 'consent',
            'access_type': 'offline'
        })
        # Constructing a URL
        auth_url = "%s?%s" % (authority, encoded_params)
        return {
            'type': 'ir.actions.act_url',
            'target': 'self',
            'url': auth_url,
        }

    def get_office_365_tokens(self, authorize_code):
        """ Function to obtaining access token """
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        base_url = self.env['ir.config_parameter'].get_param('web.base.url')
        # Constructing parameters to send as part of the HTTP POST request
        data = {
            'code': authorize_code,
            'client_id': self.client_id,
            'grant_type': 'authorization_code',
            'scope': OFFICE_SCOPE,
            'redirect_uri': base_url + '/office/auth'
        }
        try:
            # HTTP POST request to obtain the access token
            res = requests.post(
                "https://login.microsoftonline.com/common/oauth2/v2.0/token",
                data=data, headers=headers)
            res.raise_for_status()
            response = res.json()

            if response:
                # Calculate when token expires
                expires_in = response.get('expires_in', 3600)  # Usually 3599 seconds
                expires_at = fields.Datetime.now() + timedelta(seconds=expires_in)

                # Store access token and expiry time
                self.write({
                    'access_token': response.get('access_token'),
                    'token_expires_at': expires_at,
                    'state': 'connected'
                })

                _logger.info(f"Token acquired successfully. Expires at: {expires_at}")

        except requests.HTTPError as error:
            _logger.exception("Bad Office 365 request: %s !",
                              error.response.content)
            raise error

    def check_token_validity(self):
        """Check if access token is valid, if expired return action to reconnect"""

        # Check if connected
        if not self.access_token:
            # Return action to reconnect instead of raising error
            _logger.warning(" No access token found. Redirecting to OAuth...")
            return self.action_generate_token()

        # Check if we have expiry information
        if not self.token_expires_at:
            _logger.warning("No token expiry information available.")
            # Token might still be valid, let it try
            return True

        # Calculate time until expiry
        now = fields.Datetime.now()

        # Check if token is expired
        if now >= self.token_expires_at:
            _logger.warning(f"Token expired at {self.token_expires_at}")

            # Clear the expired token
            self.write({
                'access_token': False,
                'token_expires_at': False,
                'state': 'draft'
            })

            # Return action to reconnect (will redirect user to OAuth)
            return self.action_generate_token()

        # Token is still valid
        time_until_expiry = self.token_expires_at - now
        seconds_left = time_until_expiry.total_seconds()
        _logger.debug(f"✓ Token is valid for {int(seconds_left)} more seconds")

        return True

    def action_get_office365_contacts(self):
        """ Function to import all contacts from office 365 """

        # CHECK TOKEN VALIDITY FIRST
        token_check = self.check_token_validity()
        if token_check != True:
            return token_check

        # Defining the API endpoint for Office 365 contacts
        api_endpoint = 'https://graph.microsoft.com/v1.0/me/contacts'
        # Setting the Authorization header with the access token
        headers = {
            'Authorization': f'Bearer {self.access_token}'
        }

        try:
            # Making a GET request to the API endpoint
            response = requests.get(api_endpoint, headers=headers)
            response.raise_for_status()
            # Parse and process the JSON response
            contacts_data = response.json()

            _logger.info(f"Retrieved {len(contacts_data.get('value', []))} contacts from Office 365")

            # Track contacts processed in this import
            imported_count = 0
            updated_count = 0

            for contact in contacts_data.get('value', []):
                office_365_id = contact.get('id')

                # Extract contact information
                email = ''
                street = city = zip = ''
                state_id = country_id = None

                if 'emailAddresses' in contact and contact['emailAddresses']:
                    email = contact['emailAddresses'][0].get('address', '')

                if 'homeAddress' in contact and contact['homeAddress']:
                    street = contact['homeAddress'].get('street', '')
                    city = contact['homeAddress'].get('city', '')
                    zip = contact['homeAddress'].get('postalCode', '')

                    state_name = contact['homeAddress'].get('state', '')
                    if state_name:
                        state_id = self.env['res.country.state'].sudo().search(
                            [('name', '=', state_name)], limit=1)

                    country_name = contact['homeAddress'].get('countryOrRegion', '')
                    if country_name:
                        country_id = self.env['res.country'].sudo().search(
                            [('name', '=', country_name)], limit=1)

                # Prepare contact data
                contact_vals = {
                    'name': contact.get('displayName', 'Unknown'),
                    'function': contact.get('jobTitle', ''),
                    'company': contact.get('companyName', ''),
                    'department': contact.get('department', ''),
                    'mobile': contact.get('mobilePhone', ''),
                    'email': email,
                    'comment': contact.get('personalNotes', ''),
                    'street': street,
                    'city': city,
                    'state_id': state_id.id if state_id else False,
                    'country_id': country_id.id if country_id else False,
                    'zip': zip,
                    'office_365_contact': office_365_id,
                    'connector_id': self.id
                }

                # Check if office.contacts record exists
                existing_office_contact = self.env['office.contacts'].sudo().search(
                    [('office_365_contact', '=', office_365_id)], limit=1)

                if existing_office_contact:
                    # Update existing office.contacts record
                    existing_office_contact.write(contact_vals)
                    updated_count += 1
                    _logger.info(f"Updated: {contact_vals['name']}")
                else:
                    # Create new office.contacts record
                    new_office_contact = self.env['office.contacts'].create(contact_vals)
                    imported_count += 1
                    _logger.info(f"➕ Created: {contact_vals['name']}")

                    # Also update/create res.partner
                    existing_office_contact = new_office_contact

                # Now sync with res.partner
                res_partner = self.env['res.partner'].sudo().search(
                    [('office_365_contact', '=', office_365_id)], limit=1)

                partner_vals = {
                    'name': contact_vals['name'],
                    'mobile': contact_vals['mobile'],
                    'email': contact_vals['email'],
                    'comment': contact_vals['comment'],
                    'function': contact_vals['function'],
                    'street': contact_vals['street'],
                    'city': contact_vals['city'],
                    'state_id': contact_vals['state_id'],
                    'country_id': contact_vals['country_id'],
                    'zip': contact_vals['zip'],
                    'office_365_contact': office_365_id,
                    'import_id': existing_office_contact.id,
                    'is_imported_contacts': True
                }

                if res_partner:
                    # Update existing res.partner
                    res_partner.write(partner_vals)
                else:
                    # Create new res.partner
                    self.env['res.partner'].sudo().create(partner_vals)

                # Add to processed list
                if {contact_vals['name']: email} not in processed_contacts:
                    processed_contacts.append({contact_vals['name']: email})

            if imported_count > 0 or updated_count > 0:
                self.is_imported_min_one = True
                message = f"✓ Import complete! {imported_count} new, {updated_count} updated"
                _logger.info(message)

                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'message': message,
                        'type': 'success',
                        'sticky': False
                    }
                }
            else:
                raise ValidationError("No contacts to import")

        except requests.HTTPError as error:
            _logger.error(f"HTTP error during import: {error}")
            raise ValueError(error)

    def action_export_contacts(self):
        """ Function to export contacts into office 365 - IMPROVED with ID storage """

        # CHECK TOKEN VALIDITY FIRST
        token_check = self.check_token_validity()
        if token_check != True:
            return token_check

        api_url = "https://graph.microsoft.com/v1.0/me/contacts"
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json"
        }

        # Fetch existing contacts from Office 365
        existing_response = requests.get(api_url, headers=headers)
        existing_contact_emails = {}  # Changed to dict to store {email: office_id}

        if existing_response.status_code == 200:
            office_contacts = existing_response.json().get('value', [])
            for office_contact in office_contacts:
                email_addresses = office_contact.get('emailAddresses', [])
                if email_addresses:
                    email = email_addresses[0].get('address', '').lower().strip()
                    office_id = office_contact.get('id')
                    if email and office_id:
                        existing_contact_emails[email] = office_id
            _logger.info(f"Found {len(existing_contact_emails)} existing contacts")

        # Export Odoo contacts
        odoo_contacts = self.env['res.partner'].sudo().search([
            ('email', '!=', False)
        ])

        exported_count = 0
        skipped_count = 0

        for contact in odoo_contacts:
            contact_email = (contact.email or '').lower().strip()

            # Skip if already exists
            if contact_email in existing_contact_emails:
                skipped_count += 1
                if not contact.is_exported_contact:
                    office_365_id = existing_contact_emails[contact_email]

                    # Update with Office 365 ID
                    contact.with_context(skip_sync=True).write({
                        'is_exported_contact': True,
                        'office_365_contact': office_365_id,
                        'automatic_sync_to_office': True
                    })

                    # Also create office.contacts record for this
                    existing_office_contact = self.env['office.contacts'].sudo().search(
                        [('office_365_contact', '=', office_365_id)], limit=1)

                    if not existing_office_contact:
                        self.env['office.contacts'].create({
                            'name': contact.name,
                            'function': contact.function,
                            'mobile': contact.mobile,
                            'email': contact.email,
                            'comment': contact.comment,
                            'street': contact.street,
                            'city': contact.city,
                            'state_id': contact.state_id.id if contact.state_id else False,
                            'country_id': contact.country_id.id if contact.country_id else False,
                            'zip': contact.zip,
                            'office_365_contact': office_365_id,
                            'connector_id': self.id
                        })
                continue

            # Skip if already processed
            if (contact.is_exported_contact or contact.is_imported_contacts or
                    {contact.name: contact.email} in processed_contacts):
                skipped_count += 1
                continue

            # Prepare contact data
            contact_data = {
                "givenName": contact.name,
                "displayName": contact.name,
                "emailAddresses": [{"address": contact.email, "name": contact.name}],
                "homeAddress": {
                    'street': contact.street if contact.street else None,
                    'city': contact.city if contact.city else None,
                    'state': contact.state_id.name if contact.state_id else None,
                    'countryOrRegion': contact.country_id.name if contact.country_id else None,
                    'postalCode': contact.zip if contact.zip else None
                },
                'personalNotes': re.sub(r'<.*?>', '', contact.comment) if contact.comment else None,
                'jobTitle': contact.function if contact.function else None,
                'mobilePhone': contact.mobile if contact.mobile else None,
                'businessPhones': [contact.phone] if contact.phone else []
            }

            # Create contact in Office 365
            response = requests.post(api_url, json=contact_data, headers=headers)

            if response.status_code == 201:
                exported_count += 1

                # Get the created contact details including Office 365 ID
                created_contact = response.json()
                office_365_id = created_contact.get('id')

                # Update contact with export flag and Office 365 ID
                contact.with_context(skip_sync=True).write({
                    'is_exported_contact': True,
                    'office_365_contact': office_365_id,
                    'automatic_sync_to_office': True
                })

                # Create office.contacts record
                self.env['office.contacts'].create({
                    'name': contact.name,
                    'function': contact.function,
                    'mobile': contact.mobile,
                    'email': contact.email,
                    'comment': contact.comment,
                    'street': contact.street,
                    'city': contact.city,
                    'state_id': contact.state_id.id if contact.state_id else False,
                    'country_id': contact.country_id.id if contact.country_id else False,
                    'zip': contact.zip,
                    'office_365_contact': office_365_id,
                    'connector_id': self.id
                })

                processed_contacts.append({contact.name: contact.email})
            else:
                _logger.error(f"Error exporting {contact.name}: {response.text}")

        # Return success message
        message = f'Exported {exported_count} contact(s)'
        if skipped_count > 0:
            message += f', skipped {skipped_count} existing'
        message += '. Auto-sync enabled for exported contacts.'

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {'message': message, 'type': 'success', 'sticky': False}
        }

    def action_import_todo(self):
        """ Function to import todo activities """

        # CHECK TOKEN VALIDITY FIRST
        token_check = self.check_token_validity()
        if token_check != True:
            return token_check

        # Defines the API endpoint for tasks and to-dos
        api_url = 'https://graph.microsoft.com/v1.0/me/todo/lists'
        # Defines headers with the access token
        headers = {
            'Authorization': 'Bearer ' + self.access_token,
            'Content-Type': 'application/json',
        }

        # Making a GET request to fetch tasks and to-dos
        response = requests.get(api_url, headers=headers)
        self.write({'todo_ids': [(5, 0)]})
        # Checking if the request was successful

        if response.status_code == 200:

            task_lists = response.json().get('value', [])
            all_tasks = []
            # Fetching tasks from default task list
            for task_list in task_lists:
                task_list_id = task_list['id']
                tasks_url = (f'https://graph.microsoft.com/v1.0/me/todo/lists/'
                             f'{task_list_id}/tasks')
                tasks_response = requests.get(tasks_url, headers=headers)
                if tasks_response.status_code == 200:
                    tasks = tasks_response.json().get('value', [])
                    all_tasks.extend(tasks)
                else:
                    raise ValidationError(
                        "Failed to retrieve tasks from task list")
            due_date = fields.Date.today()
            todo_lines = []
            for task in all_tasks:
                # Taking the task whose status is not completed
                if task['status'] != 'completed':
                    if 'dueDateTime' in task:
                        due_date_time = task['dueDateTime']['dateTime']
                        due_date_time = due_date_time[:-8]
                        date_time_obj = datetime.strptime(
                            due_date_time, '%Y-%m-%dT%H:%M:%S')
                        due_date = date_time_obj.date() + timedelta(days=1)
                    activity = self.env['mail.activity.type'].sudo().search(
                        [('name', '=', 'To Do')])
                    # Checking for duplicates
                    if {task['title']: due_date} not in processed_tasks:
                        processed_tasks.append({task['title']: due_date})
                    to_do = self.env['mail.activity'].sudo().search([
                        ('activity_type_id', '=', activity.id),
                        ('summary', '=', task['title']),
                        ('date_deadline', '=', due_date)])
                    # Creating a record in mail_activity
                    if not to_do:
                        self.env['mail.activity'].create({
                            'summary': task['title'],
                            'date_deadline': due_date,
                            'activity_type_id': activity.id,
                            'res_model_id': self.env['ir.model']._get_id(
                                'res.partner'),
                            'res_id': self.user_id.partner_id.id
                        })
                        todo_val = (0, 0, {
                            'title': task['title'],
                            'due_date': due_date,
                        })
                        todo_lines.append(todo_val)
            self.write({'todo_ids': todo_lines})
        else:
            raise ValidationError("Failed to retrieve tasks and to-dos")

    def action_export_tasks(self):
        """ Function to export tasks into office 365 """

        # CHECK TOKEN VALIDITY FIRST
        token_check = self.check_token_validity()
        if token_check != True:
            return token_check

        # Office 365 To-Do API endpoint for creating tasks
        todo_api_endpoint = 'https://graph.microsoft.com/v1.0/me/todo/lists'
        headers = {
            'Authorization': 'Bearer ' + self.access_token,
        }
        response = requests.get(todo_api_endpoint, headers=headers)
        if response.status_code == 200:
            task_lists = response.json().get('value', [])
            # Finding the default task list (usually named 'Tasks')
            # Look for "Odoo Tasks" list
            odoo_list = next(
                (lst for lst in task_lists if
                 lst.get('displayName') == 'Odoo Tasks'),  # Changed from 'Tasks'
                None
            )
            # If "Odoo Tasks" list doesn't exist, create it
            if not odoo_list:
                create_list_data = {'displayName': 'Odoo Tasks'}
                create_response = requests.post(
                    todo_api_endpoint,
                    headers={'Authorization': 'Bearer ' + self.access_token,
                             'Content-Type': 'application/json'},
                    json=create_list_data
                )
                if create_response.status_code == 201:
                    odoo_list = create_response.json()
                else:
                    raise ValidationError("Failed to create Odoo Tasks list")

            # Use the Odoo Tasks list ID
            default_list_id = odoo_list['id']
        else:
            raise ValidationError("Failed to retrieve task lists")
        # Taking all the activities related to the user
        user_activity = self.env['mail.activity'].sudo().search(
            [('res_model', '=', 'res.partner'),
             ('user_id', '=', self.user_id.id)])
        for activity in user_activity:
            due_date = datetime.strptime(
                str(activity.date_deadline), "%Y-%m-%d")
            due_datetime = due_date.strftime(
                '%Y-%m-%dT%H:%M:%S.%f')[:-3] + '0000'
            local_timezone = datetime.now(
                pytz.utc).astimezone().tzinfo
            # Creating the task format
            task_data = {
                'title': activity.summary,
                'dueDateTime': {'dateTime': due_datetime,
                                'timeZone': str(local_timezone)}
            }
            if {activity.summary: activity.date_deadline} in processed_tasks:
                continue
            api_url = (f'https://graph.microsoft.com/v1.0/me/todo/lists/'
                       f'{default_list_id}/tasks')
            # HTTP headers with authorization
            headers = {
                'Authorization': 'Bearer ' + self.access_token,
                'Content-Type': 'application/json'
            }
            # Sending the POST request to create the task
            response = requests.post(api_url, headers=headers, json=task_data)
            if response.status_code != 201:
                self.is_task_export_error = True
                raise ValidationError("Error in creating task")
            # Adding the task and deadline date to the processed_tasks list
            if ({activity.summary: activity.date_deadline} not in
                    processed_tasks):
                processed_tasks.append(
                    {activity.summary: activity.date_deadline})
        if not self.is_task_export_error:
            return {'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {'message': 'Task Created Successfully',
                               'type': 'success', 'sticky': False}}

    def action_push_events(self):
        """ Function to push calendar events in office 365 for employee leaves
        in odoo """

        # CHECK TOKEN VALIDITY FIRST
        token_check = self.check_token_validity()
        if token_check != True:
            return token_check

        # Defining the event details
        user_leaves = self.env['hr.leave'].sudo().search([
            ('user_id', '=', self.user_id.id), ('state', '=', 'validate')])
        local_timezone = datetime.now(
            pytz.utc).astimezone().tzinfo
        for leave in user_leaves:
            from_date = leave.date_from.strftime("%Y-%m-%dT%H:%M:%S")
            to_date = leave.date_to.strftime("%Y-%m-%dT%H:%M:%S")
            # Creating the event data
            event_data = {
                "subject": leave.private_name if leave.private_name else None,
                "start": {
                    "dateTime": from_date,
                    "timeZone": str(local_timezone)
                },
                "end": {
                    "dateTime": to_date,
                    "timeZone": str(local_timezone)
                }
            }
            if {'subject': leave.private_name, 'start_date': from_date,
                'end_date': to_date} in processed_events:
                continue
            else:
                processed_events.append({'subject': leave.private_name,
                                         'start_date': from_date,
                                         'end_date': to_date})
            # HTTP POST request to create the event
            response = requests.post(
                "https://graph.microsoft.com/v1.0/me/events",
                json=event_data,
                headers={
                    "Authorization": 'Bearer ' + self.access_token,
                    "Content-Type": "application/json"
                }
            )
            if response.status_code != 201:
                self.is_event_push_error = True
                raise ValidationError("Error in creating events")
        if not self.is_event_push_error:
            return {'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {'message': 'Events Created Successfully',
                               'type': 'success', 'sticky': False}}